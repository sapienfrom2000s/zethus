"""Print one job as an eval case. Run it while the problem is still there.

It runs inside the back end pod, because only the pod can use all the tools:

    python scripts/save_eval_case.py JOB_ID "the real cause" > case.json
"""

import asyncio
import json
import sys
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from zethus.db import open_db
from zethus.mcp_tools import call_mcp_tool, list_mcp_tools
from zethus.tools import run_tool

# All the cases are from the to-do app.
NAMESPACE = "todo"
SERVICES = ["todo-web", "todo-api", "todo-postgres", "redis"]
KINDS = [
    ("apps/v1", "Deployment"),
    ("apps/v1", "ReplicaSet"),
    ("apps/v1", "StatefulSet"),
    ("v1", "Pod"),
    ("v1", "Service"),
    ("v1", "ConfigMap"),
    ("networking.k8s.io/v1", "NetworkPolicy"),
    ("autoscaling/v2", "HorizontalPodAutoscaler"),
]
# GitHub allows only about 60 calls in an hour.
MAX_COMMITS = 3


class Recorder:
    """Calls the tools, and keeps each call with its result."""

    def __init__(self, engine: AsyncEngine, mcp_names: list[str]) -> None:
        self._engine = engine
        self._mcp_names = mcp_names
        self.results: list[dict[str, Any]] = []

    def add(self, tool: str, arguments: dict[str, Any], result: str) -> None:
        self.results.append({"tool": tool, "arguments": arguments, "result": result})

    async def call(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        for saved in self.results:
            if saved["tool"] == tool and saved["arguments"] == arguments:
                answer: dict[str, Any] = json.loads(saved["result"])
                return answer
        if tool in self._mcp_names:
            result = await call_mcp_tool(tool, json.dumps(arguments))
        else:
            result = await run_tool(tool, json.dumps(arguments), self._engine)
        self.add(tool, arguments, result)
        answer = json.loads(result)
        return answer


async def fetch_messages(job_id: int, engine: AsyncEngine) -> list[dict[str, Any]]:
    query = "SELECT content FROM messages WHERE job_id = :job_id ORDER BY id"
    async with engine.begin() as conn:
        result = await conn.execute(text(query), {"job_id": job_id})
        messages = [json.loads(row.content) for row in result]
    if not messages:
        sys.exit(f"job {job_id} has no messages")
    return messages


def read_input(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """Return the alert, the service context and the logs that the LLM got first."""
    for message in messages:
        if message["role"] == "user":
            data: dict[str, Any] = json.loads(message["content"].partition("Input:\n")[2])
            return data
    sys.exit("the job has no input for the LLM")


def add_job_calls(messages: list[dict[str, Any]], recorder: Recorder) -> None:
    calls = {}
    for message in messages:
        for call in message.get("tool_calls") or []:
            calls[call["id"]] = call["function"]
        if message["role"] == "tool":
            function = calls[message["tool_call_id"]]
            if function["name"] == "submit_analysis":
                continue
            arguments = json.loads(function["arguments"])
            recorder.add(function["name"], arguments, message["content"])


async def add_cluster_calls(recorder: Recorder) -> None:
    await recorder.call("events_list", {"namespace": NAMESPACE})
    await recorder.call("pods_list_in_namespace", {"namespace": NAMESPACE})
    await recorder.call("resources_list", {"apiVersion": "v1", "kind": "Node"})
    for api_version, kind in KINDS:
        where = {"apiVersion": api_version, "kind": kind, "namespace": NAMESPACE}
        table = (await recorder.call("resources_list", where)).get("result", "")
        for line in table.splitlines()[1:]:
            # The columns are NAMESPACE, APIVERSION, KIND, NAME and more.
            name = line.split()[3]
            await recorder.call("resources_get", {**where, "name": name})
            if kind == "Pod":
                await recorder.call("pods_get", {"name": name, "namespace": NAMESPACE})


async def add_service_calls(service: str, recorder: Recorder) -> None:
    now = datetime.now(UTC)
    start = now - timedelta(hours=6)
    times = {"start": start.isoformat(), "end": now.isoformat()}
    await recorder.call("get_service_context", {"service": service})
    await recorder.call("query_logs", {"service": service, **times})


async def add_source_calls(service: str, with_code: bool, recorder: Recorder) -> None:
    """Save the infrastructure files and the newest commits, and the code if we want it."""
    files = await recorder.call("list_files", {"service": service})
    for file in files.get("files", []):
        if file["kind"] == "infrastructure" or with_code:
            where = {"service": service, "repo": file["repo"], "path": file["path"]}
            await recorder.call("read_file", where)
    answer = await recorder.call("list_commits", {"service": service})
    commits = sorted(answer.get("commits", []), key=lambda item: item["time"], reverse=True)
    for item in commits[:MAX_COMMITS]:
        where = {"service": service, "repo": item["repo"], "commit": item["commit"]}
        await recorder.call("get_commit", where)


async def save_case(job_id: int, real_cause: str, engine: AsyncEngine) -> dict[str, Any]:
    messages = await fetch_messages(job_id, engine)
    data = read_input(messages)
    mcp_tools = await list_mcp_tools()
    recorder = Recorder(engine, [tool["function"]["name"] for tool in mcp_tools])
    add_job_calls(messages, recorder)
    await add_cluster_calls(recorder)
    for service in SERVICES:
        await add_service_calls(service, recorder)
        with_code = service == data["alert"]["service"]
        await add_source_calls(service, with_code, recorder)
    return {
        "real_cause": real_cause,
        **data,
        "mcp_tools": mcp_tools,
        "tool_results": recorder.results,
    }


async def main() -> None:
    if len(sys.argv) != 3:
        sys.exit('usage: save_eval_case.py JOB_ID "the real cause"')
    engine = open_db()
    case = await save_case(int(sys.argv[1]), sys.argv[2], engine)
    await engine.dispose()
    print(json.dumps(case, indent=2, ensure_ascii=False))
    for saved in case["tool_results"]:
        if "error" in json.loads(saved["result"]):
            call = f"{saved['tool']} {json.dumps(saved['arguments'])}"
            print(f"error: {call}: {saved['result'][:150]}", file=sys.stderr)


if __name__ == "__main__":
    asyncio.run(main())

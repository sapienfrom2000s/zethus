import json
from pathlib import Path
from typing import TypedDict


class Dependency(TypedDict):
    id: str
    kind: str
    owner: str


class ContextBundle(TypedDict):
    service: str
    what_it_does: str
    notes: list[str]
    depends_on: list[Dependency]
    log_queries: list[dict[str, str]]


def fetch_context(service_id: str, data_dir: Path) -> ContextBundle:
    graph = json.loads((data_dir / "graph.json").read_text())
    nodes = {}
    for node in graph["nodes"]:
        nodes[node["id"]] = node

    service = nodes.get(service_id)
    if service is None or service["kind"] != "service":
        raise ValueError(f"unknown service: {service_id}")

    context = json.loads((data_dir / "context" / f"{service_id}.json").read_text())

    dependencies: list[Dependency] = []
    for name in service.get("depends_on", []):
        node = nodes[name]
        dependencies.append(
            {"id": name, "kind": node["kind"], "owner": node.get("owner", "")}
        )
    return {
        "service": service_id,
        "what_it_does": context["what_it_does"],
        "notes": context["notes"],
        "depends_on": dependencies,
        "log_queries": context.get("log_queries", []),
    }

import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
from scripts.load_context import load_context
from sqlalchemy.ext.asyncio import AsyncEngine

from zethus.source_code import MAX_CHARACTERS
from zethus.tools import run_tool

TODO_DIR = Path(__file__).resolve().parent.parent / "data" / "todo"
REPO = "sapienfrom2000s/proxmox-local"
SHA = "5f3941c32f5115ecc1396995a377dec039426dae"
CODE = "app/todo/api/app/redis.py"
DEPLOY = "k8s/todo/flask/deployment.yaml"
SECRET = "iac/terraform.tfstate"


class FakeGitHub(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        url = urlparse(self.path)
        path = url.path.removeprefix(f"/repos/{REPO}")
        if path == "/git/trees/HEAD":
            files = [{"type": "blob", "path": name} for name in (CODE, DEPLOY, SECRET)]
            self.answer({"tree": [{"type": "tree", "path": "app/todo/api/app"}, *files]})
        elif path == "/commits":
            commit = {"committer": {"date": "2027-01-01T15:33:53Z"}, "message": "Change"}
            query = parse_qs(url.query)
            commit["message"] = query.get("until", ["newest"])[0]
            self.answer([{"sha": SHA, "commit": commit}])
        elif path == f"/commits/{SHA}":
            files = []
            for name in (DEPLOY, SECRET):
                files.append({"filename": name, "status": "modified", "patch": f"+new {name}"})
            self.answer({"commit": {"message": "Change"}, "files": files})
        elif path == f"/contents/{CODE}":
            self.answer("x" * (MAX_CHARACTERS + 1))
        else:
            self.send_error(404)

    def answer(self, body: object) -> None:
        raw = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def todo(engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch) -> AsyncEngine:
    """A database with the services of the to-do app, and a fake GitHub."""
    asyncio.run(load_context(engine, TODO_DIR))
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeGitHub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr("zethus.source_code.GITHUB_URL", f"http://127.0.0.1:{server.server_port}")
    yield engine
    server.shutdown()
    server.server_close()


def run(engine: AsyncEngine, name: str, **arguments: str) -> dict[str, Any]:
    return json.loads(asyncio.run(run_tool(name, json.dumps(arguments), engine)))


def test_lists_only_the_files_of_the_service(todo: AsyncEngine) -> None:
    assert run(todo, "list_files", service="todo-api")["files"] == [
        {"kind": "code", "repo": REPO, "path": CODE},
        {"kind": "infrastructure", "repo": REPO, "path": DEPLOY},
    ]


def test_long_file_is_cut(todo: AsyncEngine) -> None:
    result = run(todo, "read_file", service="todo-api", repo=REPO, path=CODE)

    assert len(result["text"]) == MAX_CHARACTERS
    assert "only the first" in result["note"]


@pytest.mark.parametrize(
    ("repo", "path"),
    [
        (REPO, SECRET),
        (REPO, "app/todo/api/../../../" + SECRET),
        (REPO, "app/todo/api-other/file.py"),
        ("other/repo", CODE),
    ],
)
def test_cannot_read_other_files(todo: AsyncEngine, repo: str, path: str) -> None:
    result = run(todo, "read_file", service="todo-api", repo=repo, path=path)

    assert result == {"error": f"not a file of todo-api: {repo} {path}"}


def test_lists_the_commits_of_each_source(todo: AsyncEngine) -> None:
    commits = run(todo, "list_commits", service="todo-api")["commits"]

    assert [(commit["kind"], commit["path"]) for commit in commits] == [
        ("code", "app/todo/api"),
        ("infrastructure", "k8s/todo/flask"),
    ]
    assert commits[0]["time"] == "2027-01-01T15:33:53Z"


def test_lists_older_commits(todo: AsyncEngine) -> None:
    newest = run(todo, "list_commits", service="redis")
    older = run(todo, "list_commits", service="redis", before="2027-01-01T09:00:00Z")

    assert newest["commits"][0]["message"] == "newest"
    assert older["commits"][0]["message"] == "2027-01-01T09:00:00+00:00"


def test_wrong_time_is_an_error(todo: AsyncEngine) -> None:
    result = run(todo, "list_commits", service="redis", before="yesterday")

    assert result == {"error": "not a time like 2026-12-28T09:00:00Z: yesterday"}


def test_commit_shows_only_the_files_of_the_service(todo: AsyncEngine) -> None:
    result = run(todo, "get_commit", service="todo-api", repo=REPO, commit=SHA)

    assert result == {"message": "Change", "text": f"modified {DEPLOY}\n+new {DEPLOY}\n\n"}


@pytest.mark.parametrize(
    ("repo", "commit", "error"),
    [
        (REPO, SHA, "this commit changed no file of redis"),
        ("other/repo", SHA, "not a repo of redis: other/repo"),
        (REPO, "../../user", "not a commit: ../../user"),
    ],
)
def test_wrong_commit_is_an_error(todo: AsyncEngine, repo: str, commit: str, error: str) -> None:
    result = run(todo, "get_commit", service="redis", repo=repo, commit=commit)

    assert result == {"error": error}


def test_github_problem_is_an_error(todo: AsyncEngine) -> None:
    result = run(todo, "get_commit", service="redis", repo=REPO, commit="0000000")

    assert result["error"].startswith("GitHub did not answer")


def test_service_without_sources_is_an_error(todo: AsyncEngine) -> None:
    result = run(todo, "list_files", service="web-bff")

    assert result == {"error": "we do not know where the source code of web-bff is"}

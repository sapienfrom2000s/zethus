"""Reads the source code and the Git history of a service from public GitHub repos."""

import json
import re
from datetime import datetime
from typing import TypedDict
from urllib.parse import quote

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

GITHUB_URL = "https://api.github.com"
MAX_COMMITS = 10
MAX_CHARACTERS = 20_000
COMMIT = re.compile("[0-9a-f]{7,40}")


class Source(TypedDict):
    kind: str  # "code" or "infrastructure"
    repo: str
    path: str  # a folder or one file


async def list_files(service: str, engine: AsyncEngine) -> dict[str, object]:
    sources = await _fetch_sources(service, engine)
    files = []
    for repo in sorted({source["repo"] for source in sources}):
        tree = (await _ask_github(f"/repos/{repo}/git/trees/HEAD", {"recursive": "1"})).json()
        for item in tree["tree"]:
            source = _find_source(sources, repo, item["path"])
            if source and item["type"] == "blob":
                files.append({"kind": source["kind"], "repo": repo, "path": item["path"]})
    return {"service": service, "files": files}


async def read_file(service: str, repo: str, path: str, engine: AsyncEngine) -> dict[str, object]:
    sources = await _fetch_sources(service, engine)
    if not _find_source(sources, repo, path):
        raise ValueError(f"not a file of {service}: {repo} {path}")
    response = await _ask_github(f"/repos/{repo}/contents/{quote(path)}", {})
    return {"repo": repo, "path": path, **_shorten(response.text)}


async def list_commits(
    service: str, before: datetime | None, engine: AsyncEngine
) -> dict[str, object]:
    commits = []
    for source in await _fetch_sources(service, engine):
        params = {"path": source["path"], "per_page": str(MAX_COMMITS)}
        if before:
            params["until"] = before.isoformat()
        response = await _ask_github(f"/repos/{source['repo']}/commits", params)
        for item in response.json():
            commits.append(
                {
                    "kind": source["kind"],
                    "repo": source["repo"],
                    "path": source["path"],
                    "commit": item["sha"],
                    "time": item["commit"]["committer"]["date"],
                    "message": item["commit"]["message"],
                }
            )
    return {"service": service, "commits": commits}


async def get_commit(
    service: str, repo: str, commit: str, engine: AsyncEngine
) -> dict[str, object]:
    sources = await _fetch_sources(service, engine)
    if repo not in [source["repo"] for source in sources]:
        raise ValueError(f"not a repo of {service}: {repo}")
    if not COMMIT.fullmatch(commit):
        raise ValueError(f"not a commit: {commit}")
    body = (await _ask_github(f"/repos/{repo}/commits/{commit}", {})).json()
    changes = ""
    for file in body["files"]:
        if _find_source(sources, repo, file["filename"]):
            # GitHub gives no patch for a binary or a very big file.
            patch = file.get("patch", "no text to show")
            changes += f"{file['status']} {file['filename']}\n{patch}\n\n"
    if not changes:
        raise ValueError(f"this commit changed no file of {service}")
    return {"message": body["commit"]["message"], **_shorten(changes)}


async def _fetch_sources(service: str, engine: AsyncEngine) -> list[Source]:
    async with engine.begin() as conn:
        result = await conn.execute(
            text("SELECT sources FROM services WHERE name = :name"), {"name": service}
        )
        row = result.first()
    if row is None:
        raise ValueError(f"unknown service: {service}")
    sources: list[Source] = json.loads(row.sources)
    if not sources:
        raise ValueError(f"we do not know where the source code of {service} is")
    return sources


def _find_source(sources: list[Source], repo: str, path: str) -> Source | None:
    """Return None when the path is not in the sources, so the LLM must not read it."""
    if ".." in path.split("/"):
        return None
    for source in sources:
        if source["repo"] != repo:
            continue
        if path == source["path"] or path.startswith(source["path"] + "/"):
            return source
    return None


async def _ask_github(path: str, params: dict[str, str]) -> httpx.Response:
    # "raw" gives the text of a file. For everything else, GitHub still gives JSON.
    headers = {"Accept": "application/vnd.github.raw+json"}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(GITHUB_URL + path, params=params, headers=headers)
            response.raise_for_status()
    except httpx.HTTPError as error:
        raise ValueError(f"GitHub did not answer: {error}") from error
    return response


def _shorten(content: str) -> dict[str, str]:
    if len(content) <= MAX_CHARACTERS:
        return {"text": content}
    note = f"showing only the first {MAX_CHARACTERS} characters"
    return {"text": content[:MAX_CHARACTERS], "note": note}

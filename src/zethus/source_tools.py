"""The tools for source code and Git history, in the format of the LLM."""

SERVICE = {"type": "string", "description": "Service name, for example todo-api"}
REPO = {"type": "string", "description": "The repo from list_files or list_commits"}
PATH = {"type": "string", "description": "The path from list_files"}
BEFORE = {
    "type": "string",
    "description": "Get only commits up to this time in UTC, for example 2026-12-28T09:00:00Z."
    " Leave it out to get the newest commits.",
}
COMMIT = {"type": "string", "description": "The commit from list_commits"}


def _tool(
    name: str, description: str, properties: dict[str, object], required: list[str]
) -> dict[str, object]:
    parameters = {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }
    function = {"name": name, "description": description, "parameters": parameters}
    return {"type": "function", "function": function}


SOURCE_TOOLS = [
    _tool(
        "list_files",
        "List the files of one service, as they are in Git now. The kind is code, or infrastructure"
        " for the files that say how the service runs, for example its Kubernetes files.",
        {"service": SERVICE},
        ["service"],
    ),
    _tool(
        "read_file",
        "Read one code or infrastructure file of a service, as it is in Git now.",
        {"service": SERVICE, "repo": REPO, "path": PATH},
        ["service", "repo", "path"],
    ),
    _tool(
        "list_commits",
        "List 10 Git commits for the code and 10 for the infrastructure of one service, newest"
        " first, with their time. Use it to see what changed before the alert. To see older"
        " commits, call it again and set before to the time of the oldest commit you have.",
        {"service": SERVICE, "before": BEFORE},
        ["service"],
    ),
    _tool(
        "get_commit",
        "Get what one commit changed in the files of a service.",
        {"service": SERVICE, "repo": REPO, "commit": COMMIT},
        ["service", "repo", "commit"],
    ),
]

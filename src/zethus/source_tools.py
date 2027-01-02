"""The tools for source code and Git history, in the format of the LLM."""

SERVICE = {"type": "string", "description": "Service name, for example todo-api"}
REPO = {"type": "string", "description": "The repo from list_files or list_commits"}
PATH = {"type": "string", "description": "The path from list_files"}
COMMIT = {"type": "string", "description": "The commit from list_commits"}


def _tool(name: str, description: str, properties: dict[str, object]) -> dict[str, object]:
    parameters = {
        "type": "object",
        "properties": properties,
        "required": list(properties),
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
    ),
    _tool(
        "read_file",
        "Read one code or infrastructure file of a service, as it is in Git now.",
        {"service": SERVICE, "repo": REPO, "path": PATH},
    ),
    _tool(
        "list_commits",
        "List the newest 10 Git commits for the code and the infrastructure of one service,"
        " with their time. Use it to see what changed before the alert.",
        {"service": SERVICE},
    ),
    _tool(
        "get_commit",
        "Get what one commit changed in the files of a service.",
        {"service": SERVICE, "repo": REPO, "commit": COMMIT},
    ),
]

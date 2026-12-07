import json
from pathlib import Path

GRAPH = Path(__file__).resolve().parent.parent / "data" / "graph.json"


def load_graph() -> dict[str, list[dict[str, object]]]:
    return json.loads(GRAPH.read_text())


def test_every_id_is_unique():
    ids = [node["id"] for node in load_graph()["nodes"]]
    assert len(ids) == len(set(ids))


def test_every_dependency_exists():
    nodes = load_graph()["nodes"]
    ids = {node["id"] for node in nodes}
    missing = [d for node in nodes for d in node.get("depends_on", []) if d not in ids]
    assert missing == []

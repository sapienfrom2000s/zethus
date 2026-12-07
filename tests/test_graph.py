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
    ids = [node["id"] for node in nodes]
    for node in nodes:
        for name in node.get("depends_on", []):
            assert name in ids, f"{node['id']} depends on {name}, but that node does not exist"


def test_every_service_has_a_context_file():
    for node in load_graph()["nodes"]:
        if node["kind"] == "service":
            path = GRAPH.parent / "context" / f"{node['id']}.json"
            assert path.exists(), f"{node['id']} has no context file"
            json.loads(path.read_text())

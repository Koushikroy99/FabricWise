"""Export exactly the existing engine outputs for the offline console."""
import json
from importlib.resources import as_file, files
from pathlib import Path

from fabricwise.adapters.file_import import read_document
from fabricwise.commands.actions import EXAMPLES, execute_request
from fabricwise.commands.inputs import checked_request
from fabricwise.graph.builder import build_graph
from fabricwise.reports import render

EXTRA_EXAMPLES = {
    "roce_v2_pfc_mismatch": "RoCEv2 PFC mismatch",
    "infiniband_active_ports": "InfiniBand active ports",
    "roce_v2_congestion": "RoCEv2 congestion diagnostics",
}
ROOT = Path(__file__).resolve().parents[2]


def bundle(name, request):
    report = execute_request(request)
    graph = build_graph(request.snapshot).graph
    nodes = [{"id": node, "type": attrs["resource_type"], "attributes": attrs["attributes"]}
             for node, attrs in graph.nodes(data=True)]
    edges = []
    seen = set()
    for source, target, attrs in graph.edges(data=True):
        relation = attrs["relationship"]
        identity = (relation, attrs.get("link_id") or attrs.get("connection_id"),
                    *sorted((source, target)))
        if identity in seen:
            continue
        seen.add(identity)
        edges.append({"source": source, "target": target, **attrs})
    return {
        "id": name,
        "name": EXTRA_EXAMPLES.get(name, EXAMPLES.get(name, ("Imported assessment", ""))[0]),
        "report": report.model_dump(mode="json"),
        "nodes": nodes,
        "edges": edges,
        "terminal": render(report, "terminal"),
        "markdown": render(report, "markdown"),
    }


def example(name):
    if name in EXTRA_EXAMPLES:
        path = ROOT / "examples" / "assessments" / (name + ".yaml")
        return bundle(name, checked_request(read_document(path)))
    if name not in EXAMPLES:
        raise ValueError("Unknown example")
    with as_file(files("fabricwise.example_data").joinpath(name + ".yaml")) as path:
        return bundle(name, checked_request(read_document(path)))


if __name__ == "__main__":
    destination = Path(__file__).resolve().parents[1] / "public" / "assessments.json"
    destination.write_text(json.dumps([example(name) for name in (*EXAMPLES, *EXTRA_EXAMPLES)], separators=(",", ":")),
                           encoding="utf-8")
    print("Generated", destination)

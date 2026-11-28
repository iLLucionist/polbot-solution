from fastapi.testclient import TestClient
from tests.live_view import GRAPH, GRAPH_TRACE, LINK_TRACE, LOCALHOST, live_view_app, read_events

from polbot.retrieval.trace_hub import TraceHub


def test_events_route_sends_one_message_per_search() -> None:
    hub = TraceHub(queue_length=4)

    with TestClient(live_view_app(hub), base_url=LOCALHOST) as client:
        events = read_events(client, hub, [GRAPH_TRACE, LINK_TRACE])

    assert events == [
        ("graph", GRAPH_TRACE.model_dump(mode="json")),
        ("links", LINK_TRACE.model_dump(mode="json")),
    ]


def test_graph_route_sends_the_graph_it_was_given() -> None:
    hub = TraceHub(queue_length=4)

    with TestClient(live_view_app(hub), base_url=LOCALHOST) as client:
        response = client.get("/liveview/api/graph")

    assert response.status_code == 200
    assert response.json() == {
        "nodes": [node.model_dump(mode="json") for node in GRAPH.nodes],
        "edges": [
            {"source": edge.source, "target": edge.target, "kind": edge.kind}
            for edge in GRAPH.edges
        ],
    }

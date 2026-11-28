from typing import Any, cast

import pytest
from fastapi.testclient import TestClient
from tests.live_view import GRAPH_TRACE, LINK_TRACE, LOCALHOST, live_view_app, read_events

from polbot.retrieval.trace_hub import SearchTrace, TraceHub
from polbot_contracts.search_trace import LinkTrace

# Every field name of the two traces: IDs, kinds and steps, nothing that holds text.
TRACE_FIELDS = {
    "seeds", "steps", "skipped", "sections", "chosen",
    "concept", "word", "level", "origin", "reached", "edge", "section", "concepts",
    "hits", "links", "hit", "candidate", "kind", "through",
}  # fmt: skip


def field_names(value: Any) -> set[str]:
    names: set[str] = set()
    if isinstance(value, dict):
        for key, item in cast(dict[str, Any], value).items():
            names |= {key} | field_names(item)
    if isinstance(value, list):
        for item in cast(list[Any], value):
            names |= field_names(item)
    return names


@pytest.mark.parametrize("path", ["/liveview/api/graph", "/liveview/api/events"])
def test_live_view_refuses_a_host_that_is_not_localhost(path: str) -> None:
    hub = TraceHub(queue_length=4)

    with TestClient(live_view_app(hub), base_url="https://polbot.tunnel.example") as client:
        response = client.get(path)

    assert response.status_code == 404


def test_slow_viewer_never_blocks_a_search() -> None:
    hub = TraceHub(queue_length=2)
    traces = [LinkTrace(links=(), chosen=(f"chunk-{n}",)) for n in range(10)]

    with hub.subscribe() as slow, hub.subscribe() as fast:
        received: list[SearchTrace] = []
        for trace in traces:
            hub.publish(trace)
            received.append(fast.get_nowait())

        assert received == traces
        assert slow.qsize() == 2


def test_trace_event_holds_no_question_or_answer_text() -> None:
    hub = TraceHub(queue_length=4)

    with TestClient(live_view_app(hub), base_url=LOCALHOST) as client:
        events = read_events(client, hub, [GRAPH_TRACE, LINK_TRACE])

    assert set().union(*(field_names(data) for _, data in events)) == TRACE_FIELDS

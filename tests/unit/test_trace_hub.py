from tests.live_view import GRAPH_TRACE, LINK_TRACE

from polbot.retrieval.trace_hub import TraceHub
from polbot_contracts.search_trace import LinkTrace


def test_publish_reaches_every_subscriber() -> None:
    hub = TraceHub(queue_length=4)

    with hub.subscribe() as first, hub.subscribe() as second:
        hub.publish(GRAPH_TRACE)

        assert first.get_nowait() == GRAPH_TRACE
        assert second.get_nowait() == GRAPH_TRACE


def test_full_queue_drops_the_oldest_message() -> None:
    hub = TraceHub(queue_length=2)
    traces = [LinkTrace(links=(), chosen=(f"chunk-{n}",)) for n in range(3)]

    with hub.subscribe() as queue:
        for trace in traces:
            hub.publish(trace)

        assert [queue.get_nowait(), queue.get_nowait()] == traces[1:]
        assert queue.empty()


def test_publish_without_subscribers_does_nothing() -> None:
    hub = TraceHub(queue_length=4)

    hub.publish(LINK_TRACE)

    with hub.subscribe() as queue:
        assert queue.empty()

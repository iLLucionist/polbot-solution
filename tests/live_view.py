"""Test set-up of the live view: a small graph, a trace of each kind, an app with its router."""

import json
from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from polbot.api.live_view import create_live_view_router
from polbot.retrieval.trace_hub import SearchTrace, TraceHub
from polbot_contracts.graph import Edge, Evidence, Graph, Node
from polbot_contracts.search_trace import GraphTrace, Link, LinkTrace, PointedSection, Seed, Step

LOCALHOST = "http://localhost"

GRAPH = Graph(
    corpus_commit="0000000",
    chunk_size_tokens=512,
    chunk_count=2,
    nodes=(
        Node(id="cao", kind="document", label="Cao", aliases=("de cao",)),
        Node(
            id="cao-7-12",
            kind="section",
            label="Onbetaald verlof",
            number="7.12",
            chunk_ids=("cao-chunk-3",),
        ),
        Node(id="mobility", kind="document", label="Mobiliteitsregeling"),
        Node(
            id="mobility-4-2",
            kind="section",
            label="Verlof",
            number="4.2",
            chunk_ids=("mobility-chunk-1",),
        ),
        Node(id="unpaid-leave", kind="concept", label="onbetaald verlof"),
        Node(id="sabbatical", kind="concept", label="sabbatical"),
    ),
    edges=(
        Edge(source="cao-7-12", target="cao", kind="part_of"),
        Edge(source="mobility-4-2", target="mobility", kind="part_of"),
        Edge(
            source="mobility-4-2",
            target="cao-7-12",
            kind="refers_to",
            evidence=(Evidence(chunk_id="mobility-chunk-1", words="artikel 7.12 van de cao"),),
        ),
        Edge(source="cao-7-12", target="unpaid-leave", kind="about"),
        Edge(source="sabbatical", target="unpaid-leave", kind="is_a"),
    ),
)

GRAPH_TRACE = GraphTrace(
    seeds=(Seed(concept="sabbatical", word="sabbatical"),),
    steps=(Step(level=1, origin="sabbatical", reached="unpaid-leave", edge="is_a"),),
    skipped=(),
    sections=(
        PointedSection(section="cao-7-12", concepts=("unpaid-leave",), seeds=("sabbatical",)),
    ),
    chosen=("cao-chunk-3",),
)

LINK_TRACE = LinkTrace(
    hits=("cao-chunk-3",),
    links=(
        Link(
            hit="cao-chunk-3",
            candidate="mobility-chunk-1",
            kind="refers_to",
            through="mobility-4-2",
        ),
    ),
    chosen=("mobility-chunk-1",),
)


def live_view_app(hub: TraceHub) -> FastAPI:
    """Return an app that holds only the router of the live view, on the small graph."""
    app = FastAPI()
    app.include_router(create_live_view_router(GRAPH, hub.subscribe))
    return app


def read_events(
    client: TestClient, hub: TraceHub, traces: Sequence[SearchTrace]
) -> list[tuple[str, Any]]:
    """Open the event stream, publish the traces, and return each event as name and data.

    The traces are published in the event loop of the app, where a search publishes them.
    """
    assert client.portal is not None
    events: list[tuple[str, Any]] = []
    name = ""
    with client.stream("GET", "/liveview/api/events") as response:
        for trace in traces:
            client.portal.call(hub.publish, trace)
        for line in response.iter_lines():
            if line.startswith("event: "):
                name = line.removeprefix("event: ")
            if line.startswith("data: "):
                events.append((name, json.loads(line.removeprefix("data: "))))
            if len(events) == len(traces):
                break
    return events

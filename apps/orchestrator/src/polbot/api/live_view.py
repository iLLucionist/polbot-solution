"""The routes of the live view under `/liveview`: the graph and the traces (design §4.3).

The router gets the hub's `subscribe` as a function: the channels import nothing from
`polbot.retrieval`. The built page and the mode come with the composition in `create_app`.
"""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractContextManager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, ConfigDict

from polbot_contracts.graph import EdgeKind, Graph, GraphId, Node
from polbot_contracts.search_trace import GraphTrace, LinkTrace

TraceQueue = asyncio.Queue[GraphTrace | LinkTrace]
Subscribe = Callable[[], AbstractContextManager[TraceQueue]]

# The names a request to this machine carries in its Host header, without the port.
LOCALHOST_NAMES = frozenset({"localhost", "127.0.0.1", "::1"})


class LiveViewEdge(BaseModel):
    """One edge as the page draws it: without the words of a `refers_to`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source: GraphId
    target: GraphId
    kind: EdgeKind


class LiveViewGraph(BaseModel):
    """The nodes and edges of the graph, without what made it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    nodes: tuple[Node, ...]
    edges: tuple[LiveViewEdge, ...]


def graph_picture(graph: Graph) -> LiveViewGraph:
    """Return the nodes and edges of the graph, without the evidence of the edges.

    The evidence is text of the documents, which the page does not need.
    """
    edges = tuple(
        LiveViewEdge(source=edge.source, target=edge.target, kind=edge.kind) for edge in graph.edges
    )
    return LiveViewGraph(nodes=graph.nodes, edges=edges)


def trace_event(trace: GraphTrace | LinkTrace) -> ServerSentEvent:
    """Return the message of one trace: its kind as the event name, the trace as JSON data."""
    kind = "graph" if isinstance(trace, GraphTrace) else "links"
    return ServerSentEvent(event=kind, data=trace)


def is_localhost(hostname: str | None) -> bool:
    """Tell whether a request was sent to this machine by name or loopback address."""
    return hostname in LOCALHOST_NAMES


def refuse_other_hosts(request: Request) -> None:
    """Answer 404, as for a route that does not exist, to a request not sent to `localhost`.

    A request through a tunnel carries the tunnel's name in its Host header (design §4.3).

    Raises:
        HTTPException: 404, when the Host header names another machine.
    """
    if not is_localhost(request.url.hostname):
        raise HTTPException(status_code=404)


def create_live_view_router(graph: Graph, subscribe: Subscribe) -> APIRouter:
    """Return the routes `GET /liveview/api/graph` and `GET /liveview/api/events`.

    `subscribe` gives a queue that receives every trace while its block runs.
    """
    router = APIRouter(prefix="/liveview", dependencies=[Depends(refuse_other_hosts)])
    picture = graph_picture(graph)

    # A dependency subscribes before the answer starts, so no trace published after the
    # viewer connected is lost; the block ends when the viewer goes.
    async def subscription() -> AsyncIterator[TraceQueue]:
        """Hold one subscription for the length of the request."""
        with subscribe() as queue:
            yield queue

    @router.get("/api/graph")
    async def read_graph() -> LiveViewGraph:
        """Answer with the nodes and edges of the graph."""
        return picture

    @router.get("/api/events", response_class=EventSourceResponse)
    async def read_events(
        queue: Annotated[TraceQueue, Depends(subscription)],
    ) -> AsyncIterator[ServerSentEvent]:
        """Send one message per trace for as long as the viewer stays connected."""
        while True:
            trace = await queue.get()
            yield trace_event(trace)

    return router

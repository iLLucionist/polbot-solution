"""The hub that passes the trace of every search to each open live view (design §4.3).

The hub lives in the memory of the one replica, like the session (design §6, choice 10).
"""

import asyncio
from collections.abc import Generator
from contextlib import contextmanager

from polbot_contracts.search_trace import GraphTrace, LinkTrace

# The two traces of design §5.8, "De trace": of the search way `graph` and of the step from hits.
SearchTrace = GraphTrace | LinkTrace


class TraceHub:
    """Holds one queue of fixed length per subscriber and puts every published trace in each."""

    def __init__(self, queue_length: int) -> None:
        """Keep the length of the queue every subscriber gets."""
        self._queue_length = queue_length
        self._queues: set[asyncio.Queue[SearchTrace]] = set()

    def publish(self, trace: SearchTrace) -> None:
        """Put the trace in the queue of every subscriber; a full queue drops its oldest message.

        It never waits, so a search never waits on a viewer (design §4.3). Without
        subscribers it does nothing.
        """
        for queue in self._queues:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(trace)

    @contextmanager
    def subscribe(self) -> Generator[asyncio.Queue[SearchTrace]]:
        """Give a new queue that receives every trace published while the block runs."""
        queue: asyncio.Queue[SearchTrace] = asyncio.Queue(maxsize=self._queue_length)
        self._queues.add(queue)
        try:
            yield queue
        finally:
            self._queues.discard(queue)

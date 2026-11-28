"""The audit sink of C06: one JSON line per turn, appended to a Blob per day and replica (§15).

The path is `core/<yyyy>/<mm>/<dd>/<replica>.jsonl` in the container `audit` (design §15.3).
A write gets three attempts, each with its own time limit and together within 30 seconds:
the write comes after the time limit of the turn and holds the lock of the conversation
(design §6 keuze 10, §15.2).
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from functools import partial
from typing import Any, Protocol

from azure.core import MatchConditions
from azure.core.exceptions import ResourceExistsError, ResourceNotFoundError

from polbot.services.failure import describe_error
from polbot_contracts.audit_event import AuditEvent

logger = logging.getLogger(__name__)

# Fixed by design §15.3; foundation.bicep names the container too.
AUDIT_CONTAINER = "audit"
CORE_PREFIX = "core"

# Three attempts: at most 3 × 8 seconds plus 1 and 2 seconds of backoff, 27 seconds in
# all, within the 30 seconds of design §15.2.
ATTEMPT_TIMEOUT_SECONDS = 8.0
BACKOFF_SECONDS = (1.0, 2.0)


class AppendBlob(Protocol):
    """The part of the async `BlobClient` of the Azure SDK that `append_line` uses."""

    def append_block(self, data: bytes, **kwargs: Any) -> Awaitable[object]:
        """Add `data` to the end of the append blob."""
        ...

    def create_append_blob(self, **kwargs: Any) -> Awaitable[object]:
        """Create an empty append blob."""
        ...


class AuditContainer(Protocol):
    """The part of the async `ContainerClient` of the Azure SDK that `append_line` uses."""

    def get_blob_client(self, blob: str) -> AppendBlob:
        """Return a client for one blob in the container."""
        ...


def audit_blob_path(timestamp: datetime, replica: str) -> str:
    """Return the path of the blob for an event at `timestamp`, written by `replica`.

    The date is the date in UTC of the event, the start of the turn.
    """
    return f"{CORE_PREFIX}/{timestamp.astimezone(UTC):%Y/%m/%d}/{replica}.jsonl"


async def append_line(container: AuditContainer, path: str, line: bytes) -> None:
    """Append `line` to the append blob at `path`, and create the blob when it is missing.

    Every call has the retries of the Azure SDK off: the attempts of the sink are the
    only ones. The blob is created only if it is still missing, so a turn that created
    it a moment earlier keeps its line.
    """
    blob = container.get_blob_client(path)
    try:
        await blob.append_block(line, retry_total=0)
        return
    except ResourceNotFoundError:
        pass

    # The first line of the day of this replica: create the blob, then append.
    try:
        await blob.create_append_blob(match_condition=MatchConditions.IfMissing, retry_total=0)
    except ResourceExistsError:
        pass
    await blob.append_block(line, retry_total=0)


async def call_with_attempts(
    call: Callable[[], Awaitable[None]],
    attempt_timeout: float,
    backoff: tuple[float, ...],
    sleep: Callable[[float], Awaitable[None]],
) -> None:
    """Await `call` until it succeeds, at most once more than there are backoff delays.

    Each attempt is cut off after `attempt_timeout` seconds; after a failed attempt the
    next waits for its delay from `backoff`.

    Raises:
        Exception: The error of the last attempt, a `TimeoutError` when it was cut off.
    """
    for delay in backoff:
        try:
            async with asyncio.timeout(attempt_timeout):
                await call()
            return
        except Exception:
            await sleep(delay)
    async with asyncio.timeout(attempt_timeout):
        await call()


class BlobAuditSink:
    """Appends each audit event as one JSON line to the blob of its day and this replica."""

    def __init__(
        self,
        append: Callable[[str, bytes], Awaitable[None]],
        replica: str,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        attempt_timeout: float = ATTEMPT_TIMEOUT_SECONDS,
        backoff: tuple[float, ...] = BACKOFF_SECONDS,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        """Keep how to append a line, the replica name, the attempt policy and the clock.

        Args:
            append: Appends a line to the blob at a path; `append_line` bound to a container.
            replica: The name of this replica, the file name of its blob per day.
            sleep: Waits the backoff delay; the tests pass one that only records it.
            attempt_timeout: The time limit of one attempt, in seconds.
            backoff: The delays before the second and later attempts, in seconds.
            monotonic: The clock that times a write, in seconds.
        """
        self.append = append
        self.replica = replica
        self.sleep = sleep
        self.attempt_timeout = attempt_timeout
        self.backoff = backoff
        self.monotonic = monotonic

    async def write(self, event: AuditEvent) -> None:
        """Append the event as one line; a write that fails every attempt is logged, not raised.

        A write that succeeds logs its duration, the measure of design §15.2. The failure
        line has the fixed name `audit_write_failed`, so it can be counted, and names the
        type and place of the error, never its message (design §15.2, §16.1).
        """
        path = audit_blob_path(event.timestamp, self.replica)
        line = (event.model_dump_json() + "\n").encode("utf-8")
        started = self.monotonic()
        try:
            await call_with_attempts(
                partial(self.append, path, line), self.attempt_timeout, self.backoff, self.sleep
            )
        except Exception as error:
            logger.error("audit_write_failed: turn %s (%s)", event.turn_id, describe_error(error))
            return
        duration_ms = round((self.monotonic() - started) * 1000)
        logger.info("audit written: turn %s in %d ms", event.turn_id, duration_ms)

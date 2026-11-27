"""15-second trial: a 20-second answer streamed from a background task (design §6, keuze 10).

The handler starts the task and returns at once, so the SDK acknowledges the HTTP
request in milliseconds. The task then streams on `ctx.stream` and closes it.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Coroutine
from enum import Enum
from typing import Any

from microsoft_teams.api import MessageActivity
from microsoft_teams.apps import ActivityContext

logger = logging.getLogger(__name__)

Sleep = Callable[[float], Awaitable[None]]

# Text shown in Teams during the trial; Dutch, because users read it.
STATUS_TEXT = "Proef: ik zoek in de beleidsdocumenten…"
FIRST_TEXT_AFTER_SECONDS = 3.0
PART_INTERVAL_SECONDS = 4.25
PART_COUNT = 4
SILENCE_SECONDS = 20.0


class TrialMode(Enum):
    """The two modes of the trial; the value is the message text that asks for it."""

    STREAMED = "trial"
    SILENT = "trial silent"


def trial_mode(text: str) -> TrialMode | None:
    """Return the trial mode a message text asks for, or None for any other text.

    Case and extra spaces do not count: ` Trial  Silent ` asks for the silent mode.
    """
    normalized = " ".join(text.split()).lower()
    try:
        return TrialMode(normalized)
    except ValueError:
        return None


def answer_part(number: int) -> str:
    """Return part `number` of the streamed answer, naming the second it is sent at."""
    seconds = FIRST_TEXT_AFTER_SECONDS + (number - 1) * PART_INTERVAL_SECONDS
    return f"Deel {number} van {PART_COUNT}, na {seconds:g} s. "


async def run_trial(ctx: ActivityContext[MessageActivity], mode: TrialMode, sleep: Sleep) -> None:
    """Stream the 20-second answer of a trial mode and close the stream; log the result.

    STREAMED sends a status update at once, text after 3 s and closes at 20 s.
    SILENT sends nothing for 20 s, then the text, and closes.
    """
    # Play the mode on the stream; the task owns it from here on.
    stream = ctx.stream
    if mode is TrialMode.STREAMED:
        stream.update(STATUS_TEXT)
        await sleep(FIRST_TEXT_AFTER_SECONDS)
        for number in range(1, PART_COUNT + 1):
            stream.emit(answer_part(number))
            await sleep(PART_INTERVAL_SECONDS)
    else:
        await sleep(SILENCE_SECONDS)
        stream.emit(f"Antwoord na {SILENCE_SECONDS:g} s stilte.")

    # None means Teams took no message: the trial failed (design §4.1).
    sent = await stream.close()
    final_id = sent.id if sent else None
    logger.info(
        f"Trial {mode.name} for activity {ctx.activity.id} closed, final message {final_id}"
    )


def start_in_background(
    turn: Coroutine[Any, Any, None], tasks: set[asyncio.Task[None]]
) -> asyncio.Task[None]:
    """Run a turn as a task that outlives the handler; keep it in `tasks` until it is done.

    asyncio holds only a weak reference to a task, so `tasks` keeps it alive. A task
    is outside the SDK's error handling: a failure is logged here (design §6, keuze 10d).
    """
    task = asyncio.create_task(turn)
    tasks.add(task)
    task.add_done_callback(tasks.discard)
    task.add_done_callback(log_failure)
    return task


def log_failure(task: asyncio.Task[None]) -> None:
    """Log the exception of a finished task, if it raised one."""
    error = None if task.cancelled() else task.exception()
    if error is not None:
        logger.error("Background turn failed", exc_info=error)

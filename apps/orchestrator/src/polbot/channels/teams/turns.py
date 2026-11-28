"""Running turns: one at a time per conversation, as tasks that outlive the handler.

Teams allows one stream per chat at a time, and a turn takes longer than the 15 seconds
after which Teams delivers a message again (design §6, keuze 10). The locks and the
tasks are in the memory of this one replica.
"""

import asyncio
from collections.abc import Coroutine
from typing import Any


def conversation_lock(locks: dict[str, asyncio.Lock], conversation_id: str) -> asyncio.Lock:
    """Return the one lock of a conversation; make it when the conversation is new.

    A lock stays in `locks` until the replica restarts: one per chat, so the memory grows
    with the number of users, not with time.
    """
    return locks.setdefault(conversation_id, asyncio.Lock())


def start_in_background(turn: Coroutine[Any, Any, None], tasks: set[asyncio.Task[None]]) -> None:
    """Run a turn as a task that outlives the handler; keep it in `tasks` until it is done.

    asyncio holds only a weak reference to a task, so `tasks` keeps it alive.
    """
    task = asyncio.create_task(turn)
    tasks.add(task)
    task.add_done_callback(tasks.discard)


async def wait_for_turns(tasks: set[asyncio.Task[None]]) -> None:
    """Wait until every running turn is done; for the shutdown of the app.

    There is no limit of its own: every turn ends within its time limits, and the grace
    period of the Container App is longer than those (design §6, keuze 10d).
    """
    await asyncio.gather(*tasks, return_exceptions=True)

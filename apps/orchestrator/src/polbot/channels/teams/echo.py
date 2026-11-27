"""Echo bot on the Teams SDK: logs each activity and sends a message back (design §17 step 0).

A message that asks for the 15-second trial starts it instead of the echo.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI
from microsoft_teams.api import ActivityBase, MessageActivity
from microsoft_teams.apps import ActivityContext, App, FastAPIAdapter

from polbot.channels.teams.trial import Sleep, run_trial, start_in_background, trial_mode

logger = logging.getLogger(__name__)


def describe_activity(activity: ActivityBase) -> str:
    """Return the log line of an activity: its IDs and type, never its text."""
    return (
        f"Activity {activity.id} of type {activity.type}"
        f" from tenant {activity.conversation.tenant_id},"
        f" aadObjectId {activity.from_.aad_object_id}"
    )


async def log_activity(ctx: ActivityContext[ActivityBase]) -> None:
    """Log one INFO line for an incoming activity, then pass it on."""
    logger.info(describe_activity(ctx.activity))
    await ctx.next()


async def echo(ctx: ActivityContext[MessageActivity]) -> None:
    """Send the text of the message back to the chat it came from."""
    await ctx.send(f"You said: {ctx.activity.text}")


def create_message_handler(
    sleep: Sleep, tasks: set[asyncio.Task[None]]
) -> Callable[[ActivityContext[MessageActivity]], Awaitable[None]]:
    """Return the message handler: the trial a message asks for, the echo for any other message.

    Args:
        sleep: Waits the given number of seconds; the trial's clock.
        tasks: Holds the running trial tasks.
    """

    async def on_message(ctx: ActivityContext[MessageActivity]) -> None:
        """Start the trial the message asks for and return at once, or echo the message."""
        mode = trial_mode(ctx.activity.text)
        if mode is None:
            await echo(ctx)
            return

        # Two rules of design §6, keuze 10: do not touch ctx.stream here, and
        # return right after starting the task without waiting for anything.
        start_in_background(run_trial(ctx, mode, sleep), tasks)

    return on_message


def create_teams_app(api: FastAPI) -> App:
    """Build the Teams SDK app with the message handler, mounted on the given FastAPI app.

    The SDK reads CLIENT_ID, CLIENT_SECRET and TENANT_ID from the environment. It
    registers POST /api/messages on `api` when `App.initialize()` runs.
    """
    # Mount on our own FastAPI app: one process, one port (design §4.1).
    teams_app = App(http_server_adapter=FastAPIAdapter(app=api))

    # Log every activity first, then answer messages: the trial or the echo.
    teams_app.use(log_activity)
    teams_app.on_message(create_message_handler(asyncio.sleep, set()))
    return teams_app

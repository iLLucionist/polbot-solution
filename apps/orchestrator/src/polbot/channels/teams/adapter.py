"""Teams adapter: the SDK app on FastAPI, and the handler that gives a message to `ChatService`.

The adapter is an entrance only: it decides no outcome and writes no audit line; that is
`ChatService`, for every channel in the same way (design §5.2).
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI
from microsoft_teams.api import ActivityBase, InstalledActivity, MessageActivity
from microsoft_teams.apps import ActivityContext, App, FastAPIAdapter

from polbot.channels.teams.principal import principal_of
from polbot.channels.teams.seen_activities import SeenActivities
from polbot.channels.teams.turns import conversation_lock, start_in_background
from polbot.services.chat_service import ChatService
from polbot.services.failure import describe_error
from polbot.services.response_channel import ResponseChannel
from polbot.settings import TurnExecution

logger = logging.getLogger(__name__)

MessageContext = ActivityContext[MessageActivity]
MessageHandler = Callable[[MessageContext], Awaitable[None]]
InstallHandler = Callable[[ActivityContext[InstalledActivity]], Awaitable[None]]

# Makes the `ResponseChannel` of one turn from the context of its message.
ChannelFor = Callable[[MessageContext], ResponseChannel]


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


async def run_turn(
    ctx: MessageContext, chat_service: ChatService, channel_for: ChannelFor, lock: asyncio.Lock
) -> None:
    """Run the turn of one message as soon as its conversation is free.

    `ChatService` ends every turn itself, with the final message, the outcome and the
    audit line. What still goes wrong outside it is logged here, as the last safety net
    (design §6, keuze 10d): the activity ID with the type and the place of the error,
    never its message.
    """
    activity = ctx.activity
    try:
        # A second question in the same chat waits here, not in the handler.
        async with lock:
            await chat_service.handle(
                principal_of(activity), activity.text, channel_for(ctx), activity.conversation.id
            )
    except Exception as error:
        logger.error(
            "turn of activity %s failed outside ChatService (%s)",
            activity.id,
            describe_error(error),
        )


def create_message_handler(
    chat_service: ChatService,
    channel_for: ChannelFor,
    turn_execution: TurnExecution,
    seen: SeenActivities,
    locks: dict[str, asyncio.Lock],
    tasks: set[asyncio.Task[None]],
) -> MessageHandler:
    """Return the message handler: one turn per activity, one turn at a time per conversation.

    Args:
        chat_service: Runs the turn.
        channel_for: Makes the channel the turn answers through.
        turn_execution: `background` starts the turn as a task; `inline` runs it in the handler.
        seen: The activities that arrived before; a redelivery is ignored.
        locks: The lock of each conversation.
        tasks: Holds the running background turns.
    """

    async def on_message(ctx: MessageContext) -> None:
        """Start the turn of a message, or ignore the message when it was delivered before."""
        # A redelivered activity gets no second answer and no second audit line.
        activity = ctx.activity
        if not seen.first_delivery(activity.id):
            logger.info("Activity %s ignored: it was delivered before", activity.id)
            return

        # With background the two rules of design §6, keuze 10 hold: do not touch
        # ctx.stream here, and return right after starting the task. With inline the
        # handler waits, also for the lock; Teams then delivers the message again after
        # 15 seconds, which the check above ignores.
        turn = run_turn(
            ctx, chat_service, channel_for, conversation_lock(locks, activity.conversation.id)
        )
        if turn_execution == "background":
            start_in_background(turn, tasks)
        else:
            await turn

    return on_message


def create_install_handler(welcome: str) -> InstallHandler:
    """Return the handler that welcomes a user who installs the app (design §5.4 point 6)."""

    async def on_install(ctx: ActivityContext[InstalledActivity]) -> None:
        """Send the welcome text to the chat the app was installed in."""
        await ctx.send(welcome)

    return on_install


def create_teams_app(api: FastAPI, on_message: MessageHandler, on_install: InstallHandler) -> App:
    """Build the Teams SDK app with its two handlers, mounted on the given FastAPI app.

    The SDK reads CLIENT_ID, CLIENT_SECRET and TENANT_ID from the environment. It
    registers POST /api/messages on `api` when `App.initialize()` runs.
    """
    # Mount on our own FastAPI app: one process, one port (design §4.1).
    teams_app = App(http_server_adapter=FastAPIAdapter(app=api))

    # Log every activity first; then a message starts a turn and an install is welcomed.
    teams_app.use(log_activity)
    teams_app.on_message(on_message)
    teams_app.on_install_add(on_install)
    return teams_app

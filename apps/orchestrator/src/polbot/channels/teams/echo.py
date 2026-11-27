"""Echo bot on the Teams SDK: logs each activity and sends a message back (design §17 step 0)."""

import logging

from fastapi import FastAPI
from microsoft_teams.api import ActivityBase, MessageActivity
from microsoft_teams.apps import ActivityContext, App, FastAPIAdapter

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


def create_teams_app(api: FastAPI) -> App:
    """Build the Teams SDK app with the echo handler, mounted on the given FastAPI app.

    The SDK reads CLIENT_ID, CLIENT_SECRET and TENANT_ID from the environment. It
    registers POST /api/messages on `api` when `App.initialize()` runs.
    """
    # Mount on our own FastAPI app: one process, one port (design §4.1).
    teams_app = App(http_server_adapter=FastAPIAdapter(app=api))

    # Log every activity first, then echo messages.
    teams_app.use(log_activity)
    teams_app.on_message(echo)
    return teams_app

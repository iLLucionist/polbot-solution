"""The `ResponseChannel` of a turn in Teams: a stream that the final message closes (design §4.1).

The SDK sends the pieces of a stream in a task of its own and bundles them itself. A
status update or a piece of text that Teams refuses therefore never fails here: it shows
only when the stream is closed.
"""

from microsoft_teams.api import MessageActivity, MessageActivityInput, SentActivity
from microsoft_teams.apps import ActivityContext, StreamNotAllowedError

from polbot.channels.teams.final_message import plain_final, stream_final
from polbot.services.response_channel import DeliveryError, DeliveryReceipt, FinalAnswer


class TeamsResponseChannel:
    """Delivers one turn to the chat of its message, and keeps the text it streamed."""

    def __init__(self, ctx: ActivityContext[MessageActivity]) -> None:
        """Keep the context of the message this turn answers; nothing is sent yet."""
        self.ctx = ctx
        self.streamed = ""

    async def send_status(self, text: str) -> None:
        """Show the status update on the stream."""
        self.ctx.stream.update(text)

    async def send_delta(self, text: str) -> None:
        """Put a piece of answer text on the stream, and keep it for a plain message."""
        self.streamed += text
        self.ctx.stream.emit(text)

    async def send_final(self, answer: FinalAnswer) -> DeliveryReceipt:
        """Close the stream with the final message; send one plain message if Teams took no stream.

        Raises:
            DeliveryError: When Teams took neither the stream nor the plain message.
        """
        sender_id = self.ctx.activity.from_.id

        # The final message goes on the stream last; closing the stream sends it.
        self.ctx.stream.emit(stream_final(self.streamed, answer, sender_id))
        sent = await self._close_stream()

        # No streamed message: the complete answer once, as a plain message.
        if sent is None:
            sent = await self._send_plain(plain_final(self.streamed, answer, sender_id))
        return DeliveryReceipt(message_id=sent.id)

    async def _close_stream(self) -> SentActivity | None:
        """Close the stream and return its message, or None when Teams did not take the stream.

        Teams can refuse the final message (`StreamNotAllowedError`), or already the first
        piece: then `close()` waits 30 seconds for it and returns None.
        """
        try:
            return await self.ctx.stream.close()
        except StreamNotAllowedError:
            return None

    async def _send_plain(self, message: MessageActivityInput) -> SentActivity:
        """Send the plain message.

        Raises:
            DeliveryError: When the send fails; there is no second attempt.
        """
        try:
            return await self.ctx.send(message)
        except Exception as error:
            raise DeliveryError("Teams took neither the stream nor a plain message") from error

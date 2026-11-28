"""The `ResponseChannel` of `/v1/chat`: collects the text of a turn for one JSON answer (§5.2)."""

from collections.abc import Sequence

from polbot.models.chat import ChatResponse
from polbot.services.response_channel import DeliveryReceipt, FinalAnswer


class CollectingChannel:
    """Collects the answer text and the final answer of one turn; HTTP streams nothing yet.

    The HTTP answer has no message ID of its own, so the channel is given one.
    """

    def __init__(self, message_id: str) -> None:
        """Keep the message ID for the receipt; start with no text and no final answer."""
        self.message_id = message_id
        self.deltas: list[str] = []
        self.final: FinalAnswer | None = None

    async def send_status(self, text: str) -> None:
        """Drop the status update: the one JSON answer has no place for it."""

    async def send_delta(self, text: str) -> None:
        """Keep a piece of answer text."""
        self.deltas.append(text)

    async def send_final(self, answer: FinalAnswer) -> DeliveryReceipt:
        """Keep the final answer and return the receipt with the message ID."""
        self.final = answer
        return DeliveryReceipt(message_id=self.message_id)


def answer_text(deltas: Sequence[str], final: FinalAnswer) -> str:
    """Return the text of the answer: the streamed text with the final text below it.

    The final text stands alone when it replaces the streamed text (design §5.2), or
    when nothing was streamed.
    """
    streamed = "".join(deltas)
    if final.replaces_streamed_text or not streamed:
        return final.text
    return f"{streamed}\n\n{final.text}"


def collected_response(channel: CollectingChannel, turn_id: str) -> ChatResponse:
    """Return the JSON answer of the turn that the channel collected.

    Raises:
        RuntimeError: When the channel got no final answer; `ChatService` guarantees one,
            so this is the last safety net of the adapter (design §5.2).
    """
    final = channel.final
    if final is None:
        raise RuntimeError(f"turn {turn_id} ended without a final answer")
    return ChatResponse(
        answer=answer_text(channel.deltas, final),
        citations=final.citations,
        follow_up_questions=final.follow_up_questions,
        outcome=final.outcome,
        outcome_reason=final.outcome_reason,
        turn_id=turn_id,
    )

"""The contract between `ChatService` and a channel: the channel only delivers (design §5.2)."""

from dataclasses import dataclass
from typing import Protocol

from polbot.models.chat import Citation
from polbot_contracts.outcome import Outcome, OutcomeReason


@dataclass(frozen=True)
class FinalAnswer:
    """The closing message of a turn.

    `replaces_streamed_text` asks the channel to put this text in place of the text
    it already streamed, instead of below it (design §5.4).
    """

    text: str
    citations: tuple[Citation, ...]
    outcome: Outcome
    outcome_reason: OutcomeReason | None
    replaces_streamed_text: bool


@dataclass(frozen=True)
class DeliveryReceipt:
    """Proof that the closing message arrived, with the message ID the channel gave it."""

    message_id: str


class DeliveryError(Exception):
    """The channel could not deliver a message."""


class ResponseChannel(Protocol):
    """The port a channel adapter hands to `ChatService` for one turn."""

    async def send_status(self, text: str) -> None:
        """Show the status update.

        Raises:
            DeliveryError: When the channel could not deliver it.
        """
        ...

    async def send_delta(self, text: str) -> None:
        """Send a piece of answer text.

        Raises:
            DeliveryError: When the channel could not deliver it.
        """
        ...

    async def send_final(self, answer: FinalAnswer) -> DeliveryReceipt:
        """Send the closing message and return its receipt.

        Raises:
            DeliveryError: When the channel could not deliver it.
        """
        ...

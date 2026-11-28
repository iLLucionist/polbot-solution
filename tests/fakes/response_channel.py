"""Fake of the `ResponseChannel` port: records what it was asked to deliver."""

from typing import Literal

from polbot.services.response_channel import DeliveryError, DeliveryReceipt, FinalAnswer

Operation = Literal["send_status", "send_delta", "send_final"]


class FakeResponseChannel:
    """Records every status, delta and final answer; fails on the operations it is told to.

    `final_attempts` also holds a final answer whose delivery failed; `finals` only the delivered.
    An operation in `breaks_on` raises an error that is no `DeliveryError`: a fault of the
    channel itself.
    """

    def __init__(
        self,
        fails_on: frozenset[Operation] = frozenset(),
        breaks_on: frozenset[Operation] = frozenset(),
    ) -> None:
        """Keep the operations that raise `DeliveryError` and those that raise another error."""
        self.fails_on = fails_on
        self.breaks_on = breaks_on
        self.statuses: list[str] = []
        self.deltas: list[str] = []
        self.final_attempts: list[FinalAnswer] = []
        self.finals: list[FinalAnswer] = []

    async def send_status(self, text: str) -> None:
        """Record the status update, or fail."""
        self._fail_if_asked("send_status")
        self.statuses.append(text)

    async def send_delta(self, text: str) -> None:
        """Record the piece of answer text, or fail."""
        self._fail_if_asked("send_delta")
        self.deltas.append(text)

    async def send_final(self, answer: FinalAnswer) -> DeliveryReceipt:
        """Record the final answer and return a receipt numbered after it, or fail."""
        self.final_attempts.append(answer)
        self._fail_if_asked("send_final")
        self.finals.append(answer)
        return DeliveryReceipt(message_id=f"fake-message-{len(self.finals)}")

    def _fail_if_asked(self, operation: Operation) -> None:
        """Raise `DeliveryError` when the operation must fail, `RuntimeError` when it must break."""
        if operation in self.fails_on:
            raise DeliveryError(f"fake {operation} failed")
        if operation in self.breaks_on:
            raise RuntimeError(f"fake {operation} broke")

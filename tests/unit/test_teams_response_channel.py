import asyncio
from typing import cast

import pytest
from microsoft_teams.api import MessageActivityInput
from tests.chat_turn import ANSWER
from tests.teams_turn import (
    ANSWERED,
    FOLLOW_UPS,
    FOOTER,
    NOTICE,
    Closing,
    FakeStream,
    FakeStreamContext,
    MessageContext,
    buttons_of,
    citations_of,
    has_ai_label,
    message,
    notice,
)

from polbot.channels.teams.response_channel import TeamsResponseChannel
from polbot.services.response_channel import DeliveryError, DeliveryReceipt, FinalAnswer


def deliver(
    context: FakeStreamContext, answer: FinalAnswer, deltas: tuple[str, ...] = ()
) -> DeliveryReceipt:
    """Send the deltas and the final answer through a channel on the fake context."""

    async def turn() -> DeliveryReceipt:
        channel = TeamsResponseChannel(cast(MessageContext, context))
        for delta in deltas:
            await channel.send_delta(delta)
        return await channel.send_final(answer)

    return asyncio.run(turn())


def stream_context(closes: Closing = "sent", send_fails: bool = False) -> FakeStreamContext:
    return FakeStreamContext(message(), FakeStream(closes), send_fails)


def test_status_update_goes_to_the_stream_as_an_update() -> None:
    context = stream_context()
    channel = TeamsResponseChannel(cast(MessageContext, context))

    asyncio.run(channel.send_status("Ik zoek in de beleidsdocumenten…"))

    assert context.stream.updates == ["Ik zoek in de beleidsdocumenten…"]
    assert context.stream.emitted == []


def test_answer_text_goes_to_the_stream_as_it_arrives() -> None:
    context = stream_context()

    deliver(context, ANSWERED, deltas=("De proeftijd duurt ", "twee maanden [1]."))

    assert context.stream.emitted[:2] == ["De proeftijd duurt ", "twee maanden [1]."]


def test_streamed_answer_gives_the_receipt_of_the_streamed_message() -> None:
    context = stream_context()

    receipt = deliver(context, ANSWERED, deltas=(ANSWER,))

    final = context.stream.emitted[-1]
    assert isinstance(final, MessageActivityInput)
    assert (final.text, has_ai_label(final)) == (f"\n\n{FOOTER}", True)
    assert [position for position, *_ in citations_of(final)] == [1]
    assert [title for _, title, _ in buttons_of(final)] == list(FOLLOW_UPS)
    assert receipt == DeliveryReceipt(message_id="streamed-1")
    assert context.sent == []


@pytest.mark.parametrize("closes", ["none", "not_allowed"])
def test_chat_that_takes_no_stream_gets_one_plain_message_with_sources_label_and_buttons(
    closes: Closing,
) -> None:
    context = stream_context(closes)

    receipt = deliver(context, ANSWERED, deltas=(ANSWER,))

    [plain] = context.sent
    assert isinstance(plain, MessageActivityInput)
    assert (plain.text, has_ai_label(plain)) == (f"{ANSWER}\n\n{FOOTER}", True)
    assert [position for position, *_ in citations_of(plain)] == [1]
    assert [title for _, title, _ in buttons_of(plain)] == list(FOLLOW_UPS)
    assert receipt == DeliveryReceipt(message_id="plain-1")


def test_notice_below_streamed_text_carries_the_ai_label() -> None:
    context = stream_context()

    deliver(context, notice(replaces_streamed_text=True), deltas=("De proeftijd ",))

    final = context.stream.emitted[-1]
    assert isinstance(final, MessageActivityInput)
    assert (final.text, has_ai_label(final)) == (f"\n\n{NOTICE}", True)


def test_notice_alone_carries_no_ai_label() -> None:
    context = stream_context()

    deliver(context, notice(replaces_streamed_text=False))

    [final] = context.stream.emitted
    assert isinstance(final, MessageActivityInput)
    assert (final.text, has_ai_label(final)) == (NOTICE, False)


def test_plain_message_leaves_out_streamed_text_that_the_notice_replaces() -> None:
    context = stream_context("none")

    deliver(context, notice(replaces_streamed_text=True), deltas=("De proeftijd ",))

    [plain] = context.sent
    assert isinstance(plain, MessageActivityInput)
    assert (plain.text, has_ai_label(plain)) == (NOTICE, False)


def test_plain_message_that_fails_too_is_a_delivery_error() -> None:
    context = stream_context("none", send_fails=True)

    with pytest.raises(DeliveryError) as raised:
        deliver(context, ANSWERED, deltas=(ANSWER,))

    assert isinstance(raised.value.__cause__, RuntimeError)


def test_another_error_at_closing_is_raised_without_a_plain_message() -> None:
    context = stream_context("breaks")

    with pytest.raises(RuntimeError, match="the stream broke"):
        deliver(context, ANSWERED, deltas=(ANSWER,))

    assert context.sent == []

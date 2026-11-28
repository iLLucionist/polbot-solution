import asyncio

import pytest

from polbot.api.collecting_channel import CollectingChannel, answer_text, collected_response
from polbot.services.response_channel import DeliveryReceipt, FinalAnswer

FOOTER = "De brontekst is leidend."
NOTICE = "Dit antwoord kon niet aan een bron worden gekoppeld."


def final(
    text: str, replaces_streamed_text: bool = False, follow_ups: tuple[str, ...] = ()
) -> FinalAnswer:
    return FinalAnswer(
        text=text,
        citations=(),
        follow_up_questions=follow_ups,
        outcome="insufficient_information" if replaces_streamed_text else "answered",
        outcome_reason="no_valid_citation" if replaces_streamed_text else None,
        replaces_streamed_text=replaces_streamed_text,
    )


def collect(*deltas: str, status: str | None = None, answer: FinalAnswer) -> CollectingChannel:
    channel = CollectingChannel(message_id="message-1")

    async def turn() -> None:
        if status is not None:
            await channel.send_status(status)
        for delta in deltas:
            await channel.send_delta(delta)
        await channel.send_final(answer)

    asyncio.run(turn())
    return channel


def test_streamed_text_is_joined_with_the_final_text_below_it() -> None:
    text = answer_text(["De proeftijd ", "duurt twee maanden [1]."], final(FOOTER))

    assert text == f"De proeftijd duurt twee maanden [1].\n\n{FOOTER}"


def test_final_text_replaces_the_streamed_text_when_asked() -> None:
    text = answer_text(["Iets zonder bron."], final(NOTICE, replaces_streamed_text=True))

    assert text == NOTICE


def test_final_text_stands_alone_when_nothing_was_streamed() -> None:
    text = answer_text([], final(NOTICE))

    assert text == NOTICE


def test_status_update_is_not_part_of_the_answer() -> None:
    channel = collect("Antwoord [1].", status="Ik zoek…", answer=final(FOOTER))

    response = collected_response(channel, "turn-1")

    assert response.answer == f"Antwoord [1].\n\n{FOOTER}"


def test_receipt_carries_the_message_id_the_channel_was_given() -> None:
    channel = CollectingChannel(message_id="message-7")

    receipt = asyncio.run(channel.send_final(final(FOOTER)))

    assert receipt == DeliveryReceipt(message_id="message-7")


def test_response_carries_outcome_reason_and_turn_id_of_the_final_answer() -> None:
    channel = collect("Iets zonder bron.", answer=final(NOTICE, replaces_streamed_text=True))

    response = collected_response(channel, "turn-1")

    assert (response.outcome, response.outcome_reason, response.turn_id) == (
        "insufficient_information",
        "no_valid_citation",
        "turn-1",
    )


def test_response_carries_the_follow_up_questions_of_the_final_answer() -> None:
    follow_ups = ("Wanneer eindigt de proeftijd?",)
    channel = collect("Antwoord [1].", answer=final(FOOTER, follow_ups=follow_ups))

    response = collected_response(channel, "turn-1")

    assert response.follow_up_questions == follow_ups


def test_response_without_a_final_answer_fails() -> None:
    channel = CollectingChannel(message_id="message-1")

    with pytest.raises(RuntimeError, match="turn-1 ended without a final answer"):
        collected_response(channel, "turn-1")

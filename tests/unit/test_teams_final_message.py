from microsoft_teams.api import MessageActivityInput
from tests.chat_turn import ANSWER
from tests.teams_turn import (
    ANSWERED,
    FOLLOW_UPS,
    FOOTER,
    NOTICE,
    SENDER,
    SOURCE,
    buttons_of,
    citations_of,
    has_ai_label,
    notice,
)

from polbot.channels.teams.final_message import (
    closing_text,
    final_message,
    follow_up_actions,
    plain_final,
    stream_final,
)


def shown(message: MessageActivityInput) -> tuple[str | None, int, bool, int]:
    """Return text, number of sources, AI label and number of buttons of a message."""
    return message.text, len(citations_of(message)), has_ai_label(message), len(buttons_of(message))


def test_final_text_goes_below_text_that_is_already_there() -> None:
    assert closing_text(ANSWER, ANSWERED) == f"\n\n{FOOTER}"


def test_final_text_stands_alone_without_text_above_it() -> None:
    assert closing_text("", notice(False)) == NOTICE


def test_follow_up_questions_become_im_back_buttons_for_the_sender() -> None:
    actions = follow_up_actions(FOLLOW_UPS, SENDER)

    assert actions.to == [SENDER]
    assert [(action.type, action.title, action.value) for action in actions.actions] == [
        ("imBack", question, question) for question in FOLLOW_UPS
    ]


def test_at_most_three_follow_up_questions_become_buttons() -> None:
    actions = follow_up_actions(("a?", "b?", "c?", "d?"), SENDER)

    assert [action.title for action in actions.actions] == ["a?", "b?", "c?"]


def test_source_becomes_a_citation_under_its_fragment_number() -> None:
    message = final_message(FOOTER, ANSWERED, with_ai_label=True, sender_id=SENDER)

    assert citations_of(message) == [
        (1, "CAO – 2.5 Proeftijd", "De proeftijd duurt twee maanden.", SOURCE.url)
    ]


def test_final_answer_without_questions_gets_no_suggested_actions() -> None:
    message = final_message(NOTICE, notice(False), with_ai_label=False, sender_id=SENDER)

    assert message.suggested_actions is None


def test_streamed_answer_closes_with_footer_sources_label_and_buttons() -> None:
    message = stream_final(ANSWER, ANSWERED, SENDER)

    assert shown(message) == (f"\n\n{FOOTER}", 1, True, 2)


def test_notice_below_streamed_text_gets_the_label_and_nothing_else() -> None:
    message = stream_final("De proeftijd ", notice(replaces_streamed_text=True), SENDER)

    assert shown(message) == (f"\n\n{NOTICE}", 0, True, 0)


def test_notice_alone_gets_no_label() -> None:
    message = stream_final("", notice(replaces_streamed_text=False), SENDER)

    assert shown(message) == (NOTICE, 0, False, 0)


def test_plain_message_of_an_answer_holds_the_streamed_text_and_all_the_rest() -> None:
    message = plain_final(ANSWER, ANSWERED, SENDER)

    assert shown(message) == (f"{ANSWER}\n\n{FOOTER}", 1, True, 2)


def test_plain_message_that_replaces_streamed_text_is_the_notice_alone_without_label() -> None:
    message = plain_final("De proeftijd ", notice(replaces_streamed_text=True), SENDER)

    assert shown(message) == (NOTICE, 0, False, 0)


def test_plain_message_of_a_notice_alone_is_that_notice() -> None:
    message = plain_final("", notice(replaces_streamed_text=False), SENDER)

    assert shown(message) == (NOTICE, 0, False, 0)

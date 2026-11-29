import logging
from collections.abc import Callable
from datetime import timedelta

import pytest
from tests.chat_turn import (
    ANSWER,
    HITS,
    KEPT_ANSWER,
    PRINCIPAL,
    QUESTION,
    REWRITTEN,
    START,
    TOKENS,
    Fakes,
    model_call,
    only_event,
    only_final,
    rewrite_call,
    run_turn,
)
from tests.fakes.authorization_service import FakeAuthorizationService
from tests.fakes.conversation_store import FakeConversationStore
from tests.fakes.generator import FakeGenerator
from tests.fakes.response_channel import FakeResponseChannel
from tests.fakes.retriever import FakeRetriever

from polbot.auth.access import AccessDenied
from polbot.conversation.session import Session, Turn
from polbot.generation.follow_up import FOLLOW_UP_MARKER
from polbot.generation.generator import GenerationEvent
from polbot.generation.grounded_prompt import (
    build_conversation_prompt,
    build_prompt,
    prompt_version,
)
from polbot.settings import Settings
from polbot_contracts.audit_event import TokenCounts

MakeSettings = Callable[..., Settings]

CONVERSATION = "conversation-1"
FOLLOW_UP = "En bij een vast contract?"
EARLIER = Turn(QUESTION, ANSWER)
OTHER_QUESTION = "Hoeveel vakantiedagen heb ik?"
SUGGESTED = ("Kan de proeftijd worden verlengd?", "Geldt de proeftijd ook bij een vast contract?")


@pytest.fixture
def settings(make_settings: MakeSettings) -> Settings:
    return make_settings(conversation_state="memory")


def store_with_session(
    turns: tuple[Turn, ...] = (EARLIER,), since: timedelta = timedelta(minutes=5)
) -> FakeConversationStore:
    session = Session(turns=turns, last_turn_at=START - since)
    return FakeConversationStore({(CONVERSATION, PRINCIPAL.object_id): session})


def ask(settings: Settings, fakes: Fakes, question: str = FOLLOW_UP) -> None:
    run_turn(settings, fakes, question, conversation_id=CONVERSATION)


def only_written(store: FakeConversationStore) -> Session:
    [(conversation_id, object_id, session)] = store.writes
    assert (conversation_id, object_id) == (CONVERSATION, PRINCIPAL.object_id)
    return session


def searched_questions(fakes: Fakes) -> list[str]:
    return [question for question, _ in fakes.retriever.searches]


def test_first_question_of_a_session_makes_no_rewrite_call(settings: Settings) -> None:
    fakes = Fakes(conversations=FakeConversationStore())

    ask(settings, fakes, QUESTION)

    assert fakes.rewriter.prompts == []
    assert searched_questions(fakes) == [QUESTION]


def test_follow_up_is_searched_rewritten_and_answered_as_asked(settings: Settings) -> None:
    fakes = Fakes(conversations=store_with_session())

    ask(settings, fakes)

    assert len(fakes.rewriter.prompts) == 1
    assert searched_questions(fakes) == [REWRITTEN]
    [prompt] = fakes.generator.prompts
    assert prompt.message.endswith(f"<question>\n{FOLLOW_UP}\n</question>")
    assert REWRITTEN not in prompt.message


def test_answer_model_gets_the_earlier_turns_of_the_session(settings: Settings) -> None:
    fakes = Fakes(conversations=store_with_session())

    ask(settings, fakes)

    assert fakes.generator.prompts == [
        build_conversation_prompt(
            settings.grounded_prompt, settings.conversation_prompt, (EARLIER,), FOLLOW_UP, HITS
        )
    ]


def test_first_question_of_a_session_gets_the_prompt_without_a_conversation(
    settings: Settings,
) -> None:
    fakes = Fakes(conversations=FakeConversationStore())

    ask(settings, fakes, QUESTION)

    assert fakes.generator.prompts == [build_prompt(settings.grounded_prompt, QUESTION, HITS)]


def test_first_question_after_an_expired_session_gets_the_prompt_without_a_conversation(
    settings: Settings,
) -> None:
    fakes = Fakes(conversations=store_with_session(since=timedelta(minutes=20)))

    ask(settings, fakes)

    assert fakes.generator.prompts == [build_prompt(settings.grounded_prompt, FOLLOW_UP, HITS)]


def test_suggested_question_is_answered_with_the_earlier_turns(settings: Settings) -> None:
    turns = (Turn(QUESTION, KEPT_ANSWER, SUGGESTED),)
    fakes = Fakes(conversations=store_with_session(turns=turns))

    ask(settings, fakes, SUGGESTED[0])

    assert fakes.rewriter.prompts == []
    assert fakes.generator.prompts == [
        build_conversation_prompt(
            settings.grounded_prompt, settings.conversation_prompt, turns, SUGGESTED[0], HITS
        )
    ]


def test_question_that_stands_alone_goes_on_as_asked(settings: Settings) -> None:
    rewriter = FakeGenerator(rewrite_call("Hoeveel vakantiedagen heb ik per jaar?", refers=False))
    fakes = Fakes(rewriter=rewriter, conversations=store_with_session())

    ask(settings, fakes, OTHER_QUESTION)

    assert searched_questions(fakes) == [OTHER_QUESTION]
    assert only_event(fakes).rewritten_question == OTHER_QUESTION


def test_question_after_the_timeout_makes_no_rewrite_call_and_carries_the_line(
    settings: Settings,
) -> None:
    fakes = Fakes(conversations=store_with_session(since=timedelta(minutes=20)))

    ask(settings, fakes)

    texts = settings.user_texts
    assert fakes.rewriter.prompts == []
    assert searched_questions(fakes) == [FOLLOW_UP]
    assert only_final(fakes).text == f"{texts.new_conversation}\n\n{texts.footer}"


def test_line_about_a_new_conversation_stands_above_the_notice_of_a_turn_without_answer(
    settings: Settings,
) -> None:
    fakes = Fakes(
        retriever=FakeRetriever(hits=()),
        conversations=store_with_session(since=timedelta(minutes=20)),
    )

    ask(settings, fakes)

    texts = settings.user_texts
    assert only_final(fakes).text == f"{texts.new_conversation}\n\n{texts.insufficient_information}"


def test_first_question_after_a_start_carries_no_line(settings: Settings) -> None:
    fakes = Fakes(conversations=FakeConversationStore())

    ask(settings, fakes, QUESTION)

    assert only_final(fakes).text == settings.user_texts.footer


def test_expiry_is_judged_at_the_time_of_the_question(settings: Settings) -> None:
    # Open at the start of the turn, expired by the time the clock has ticked once more.
    almost = timedelta(minutes=settings.session_timeout_minutes) - timedelta(milliseconds=50)
    fakes = Fakes(conversations=store_with_session(since=almost))

    ask(settings, fakes)

    assert len(fakes.rewriter.prompts) == 1
    assert only_final(fakes).text == settings.user_texts.footer


def test_failed_rewrite_call_gives_dependency_error_and_one_audit_event(
    settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    rewriter = FakeGenerator(rewrite_call(REWRITTEN), fails_after=0)
    fakes = Fakes(rewriter=rewriter, conversations=store_with_session())

    with caplog.at_level(logging.ERROR):
        ask(settings, fakes)

    event = only_event(fakes)
    assert (event.outcome, event.outcome_reason) == ("error", "dependency_error")
    assert (event.rewritten_question, event.rewrite_calls, event.rewrite_tokens) == ("", None, None)
    assert fakes.channel.statuses == [settings.user_texts.status]
    assert fakes.retriever.searches == []
    [message] = caplog.messages
    assert "dependency_error (GenerationError at " in message
    assert FOLLOW_UP not in caplog.text


def unusable_calls(settings: Settings) -> dict[str, tuple[GenerationEvent, ...]]:
    return {
        "empty": rewrite_call(""),
        "too_long": rewrite_call("x" * (settings.max_question_chars + 1)),
        "no_json": model_call("Hoe lang duurt de proeftijd bij een vast contract?"),
        "output_limit": model_call('{"refers_to_conversation": true, "sub', status="output_limit"),
    }


@pytest.mark.parametrize("case", ["empty", "too_long", "no_json", "output_limit"])
def test_unusable_rewrite_gives_dependency_error(settings: Settings, case: str) -> None:
    rewriter = FakeGenerator(unusable_calls(settings)[case])
    fakes = Fakes(rewriter=rewriter, conversations=store_with_session())

    ask(settings, fakes)

    event = only_event(fakes)
    assert (event.outcome, event.outcome_reason) == ("error", "dependency_error")
    assert fakes.retriever.searches == []


def test_second_try_counts_both_calls_in_the_audit_event(settings: Settings) -> None:
    # A copy of a question that refers back gets a second try; the second copy is used.
    rewriter = FakeGenerator(rewrite_call(FOLLOW_UP))
    fakes = Fakes(rewriter=rewriter, conversations=store_with_session())

    ask(settings, fakes)

    event = only_event(fakes)
    assert len(rewriter.prompts) == 2
    assert (event.rewritten_question, event.rewrite_calls) == (FOLLOW_UP, 2)
    assert event.rewrite_tokens == TokenCounts(
        input_tokens=6000, output_tokens=800, reasoning_tokens=300
    )


def test_content_filter_on_the_rewrite_call_gives_blocked(settings: Settings) -> None:
    filtered = model_call(status="content_filter_input", category="jailbreak")
    fakes = Fakes(rewriter=FakeGenerator(filtered), conversations=store_with_session())

    ask(settings, fakes)

    event = only_event(fakes)
    assert (event.outcome, event.outcome_reason) == ("blocked", "content_filter_input")
    assert event.content_filter_category == "jailbreak"
    assert only_final(fakes).text == settings.user_texts.blocked_content_filter_input
    assert fakes.retriever.searches == []


def test_time_limit_covers_the_rewrite_step(make_settings: MakeSettings) -> None:
    settings = make_settings(conversation_state="memory", turn_timeout_seconds=1)
    rewriter = FakeGenerator(rewrite_call(REWRITTEN), hangs_after=0)
    fakes = Fakes(rewriter=rewriter, conversations=store_with_session())

    ask(settings, fakes)

    event = only_event(fakes)
    assert (event.outcome, event.outcome_reason) == ("error", "timeout")
    assert event.timings.rewrite_ms is None
    assert rewriter.closed


def test_audit_event_holds_the_rewritten_question_and_the_cost_of_the_rewrite_step(
    settings: Settings,
) -> None:
    fakes = Fakes(conversations=store_with_session())

    ask(settings, fakes)

    event = only_event(fakes)
    assert event.schema_version == 2
    assert (event.question, event.rewritten_question) == (FOLLOW_UP, REWRITTEN)
    assert (event.rewrite_calls, event.rewrite_tokens) == (1, TOKENS)
    # The fake clock moves 100 ms with every reading; the rewrite step holds two readings.
    assert event.timings.rewrite_ms == 100
    assert event.versions.rewrite_prompt == prompt_version(settings.rewrite_prompt)


def test_session_keeps_the_answer_without_the_block_of_follow_up_questions(
    settings: Settings,
) -> None:
    block = f"\n\n{FOLLOW_UP_MARKER}\n- Kan de proeftijd worden verlengd?"
    store = FakeConversationStore()
    fakes = Fakes(generator=FakeGenerator(model_call(ANSWER, block)), conversations=store)

    ask(settings, fakes, QUESTION)

    [kept] = only_written(store).turns
    assert kept.answer == KEPT_ANSWER


def test_session_keeps_the_question_as_asked(settings: Settings) -> None:
    store = store_with_session()
    fakes = Fakes(conversations=store)

    ask(settings, fakes)

    assert only_written(store).turns == (EARLIER, Turn(FOLLOW_UP, KEPT_ANSWER))


def test_session_keeps_the_answer_without_citation_numbers(settings: Settings) -> None:
    store = FakeConversationStore()
    answer = model_call("Twee maanden [1]. ", "Verlengen kan niet [1, 2][2].")
    fakes = Fakes(generator=FakeGenerator(answer), conversations=store)

    ask(settings, fakes, QUESTION)

    [kept] = only_written(store).turns
    assert kept.answer == "Twee maanden. Verlengen kan niet."


def test_turn_without_an_answer_in_the_documents_is_kept_without_answer(
    settings: Settings,
) -> None:
    store = FakeConversationStore()
    fakes = Fakes(retriever=FakeRetriever(hits=()), conversations=store)

    ask(settings, fakes, QUESTION)

    assert only_written(store).turns == (Turn(QUESTION, None),)


def test_turn_that_ends_in_error_is_not_kept_and_moves_the_time(settings: Settings) -> None:
    store = store_with_session()
    fakes = Fakes(retriever=FakeRetriever(hits=HITS, fails=True), conversations=store)

    ask(settings, fakes)

    assert only_event(fakes).outcome == "error"
    assert only_written(store) == Session(turns=(EARLIER,), last_turn_at=START)


def test_turn_blocked_by_the_content_filter_is_not_kept_and_moves_the_time(
    settings: Settings,
) -> None:
    store = store_with_session()
    filtered = model_call(status="content_filter_input", category="hate")
    fakes = Fakes(generator=FakeGenerator(filtered), conversations=store)

    ask(settings, fakes)

    assert only_event(fakes).outcome == "blocked"
    assert only_written(store) == Session(turns=(EARLIER,), last_turn_at=START)


def test_turn_whose_final_message_failed_is_not_kept(settings: Settings) -> None:
    store = store_with_session()
    channel = FakeResponseChannel(fails_on=frozenset({"send_final"}))
    fakes = Fakes(channel=channel, conversations=store)

    ask(settings, fakes)

    assert only_event(fakes).outcome_reason == "delivery_error"
    assert only_written(store) == Session(turns=(EARLIER,), last_turn_at=START)


def test_refused_sender_writes_no_session(settings: Settings) -> None:
    store = store_with_session()
    refused = FakeAuthorizationService(AccessDenied("not_on_allowlist"))
    fakes = Fakes(authorization=refused, conversations=store)

    ask(settings, fakes)

    assert store.writes == []
    assert fakes.rewriter.prompts == []


def test_refused_message_writes_no_session(settings: Settings) -> None:
    store = store_with_session()
    fakes = Fakes(conversations=store)

    ask(settings, fakes, "x" * (settings.max_question_chars + 1))

    assert only_event(fakes).outcome_reason == "question_too_long"
    assert store.writes == []
    assert fakes.rewriter.prompts == []


def test_session_keeps_at_most_the_configured_number_of_turns(make_settings: MakeSettings) -> None:
    settings = make_settings(conversation_state="memory", conversation_state_turns=2)
    oldest, newer = Turn("Vraag 1?", "Antwoord 1."), Turn("Vraag 2?", "Antwoord 2.")
    store = store_with_session(turns=(oldest, newer))
    fakes = Fakes(conversations=store)

    ask(settings, fakes)

    assert only_written(store).turns == (newer, Turn(FOLLOW_UP, KEPT_ANSWER))


def test_session_time_is_the_time_of_the_question(settings: Settings) -> None:
    store = FakeConversationStore()
    fakes = Fakes(conversations=store)

    ask(settings, fakes, QUESTION)

    assert only_written(store).last_turn_at == START == only_event(fakes).timestamp


def test_turn_without_a_conversation_id_of_the_channel_has_no_session(settings: Settings) -> None:
    store = store_with_session()
    fakes = Fakes(conversations=store)

    run_turn(settings, fakes, FOLLOW_UP)

    assert store.writes == []
    assert fakes.rewriter.prompts == []
    assert searched_questions(fakes) == [FOLLOW_UP]


def reading_line(settings: Settings, question: str) -> str:
    return f"{settings.user_texts.question_as_read} {question}\n\n"


def test_rewritten_question_is_shown_before_the_answer(settings: Settings) -> None:
    fakes = Fakes(conversations=store_with_session())

    ask(settings, fakes)

    assert fakes.channel.deltas[0] == reading_line(settings, REWRITTEN)
    assert "".join(fakes.channel.deltas[1:]) == ANSWER
    assert not only_final(fakes).replaces_streamed_text


def test_question_that_goes_on_as_asked_shows_no_line(settings: Settings) -> None:
    rewriter = FakeGenerator(rewrite_call("Hoeveel vakantiedagen heb ik per jaar?", refers=False))
    fakes = Fakes(rewriter=rewriter, conversations=store_with_session())

    ask(settings, fakes, OTHER_QUESTION)

    assert "".join(fakes.channel.deltas) == ANSWER


def test_line_stays_above_the_notice_of_a_turn_without_answer(settings: Settings) -> None:
    fakes = Fakes(retriever=FakeRetriever(hits=()), conversations=store_with_session())

    ask(settings, fakes)

    final = only_final(fakes)
    assert fakes.channel.deltas == [reading_line(settings, REWRITTEN)]
    assert (final.text, final.replaces_streamed_text) == (
        settings.user_texts.insufficient_information,
        False,
    )


def test_line_that_cannot_be_delivered_gives_delivery_error(settings: Settings) -> None:
    channel = FakeResponseChannel(fails_on=frozenset({"send_delta"}))
    fakes = Fakes(channel=channel, conversations=store_with_session())

    ask(settings, fakes)

    event = only_event(fakes)
    assert (event.outcome, event.outcome_reason) == ("error", "delivery_error")
    assert fakes.retriever.searches == []


def test_suggested_follow_up_question_makes_no_rewrite_call(settings: Settings) -> None:
    store = store_with_session(turns=(Turn(QUESTION, ANSWER, SUGGESTED), Turn("Vraag 2?", None)))
    fakes = Fakes(conversations=store)

    ask(settings, fakes, " kan de proeftijd  worden verlengd?")

    event = only_event(fakes)
    assert fakes.rewriter.prompts == []
    assert searched_questions(fakes) == [" kan de proeftijd  worden verlengd?"]
    assert (event.rewritten_question, event.rewrite_calls) == ("", None)
    assert "".join(fakes.channel.deltas) == ANSWER


def test_session_keeps_the_follow_up_questions_of_an_answer(settings: Settings) -> None:
    block = f"\n\n{FOLLOW_UP_MARKER}\n- {SUGGESTED[0]}\n- {SUGGESTED[1]}"
    store = FakeConversationStore()
    fakes = Fakes(generator=FakeGenerator(model_call(ANSWER, block)), conversations=store)

    ask(settings, fakes, QUESTION)

    assert only_written(store).turns == (Turn(QUESTION, KEPT_ANSWER, SUGGESTED),)
    assert only_final(fakes).follow_up_questions == SUGGESTED

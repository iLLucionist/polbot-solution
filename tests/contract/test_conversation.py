import asyncio
from collections.abc import Callable
from datetime import timedelta

import pytest
from tests.chat_turn import (
    ANSWER,
    PRINCIPAL,
    QUESTION,
    REWRITTEN,
    START,
    Fakes,
    make_service,
    model_call,
    only_final,
    run_turn,
)
from tests.fakes.generator import FakeGenerator
from tests.fakes.retriever import FakeRetriever

from polbot.conversation.memory_store import MemoryConversationStore
from polbot.conversation.session import Session, Turn
from polbot.generation.follow_up import FOLLOW_UP_MARKER
from polbot.main import build_conversation_store
from polbot.settings import Settings

MakeSettings = Callable[..., Settings]

CONVERSATION = "c1"
FOLLOW_UP = "En bij een vast contract?"
EARLIER_QUESTION = "Hoeveel uur sabbaticalverlof mag ik opsparen?"
EARLIER_ANSWER = "Je mag maximaal 1.800 uur sabbaticalverlof opsparen [1]."
EARLIER_SUGGESTION = "Hoe lang mag een sabbatical duren?"
OTHER_USER = PRINCIPAL.model_copy(update={"object_id": "00000000-0000-0000-0000-0000000000ee"})


def open_session() -> Session:
    return Session(
        turns=(Turn(EARLIER_QUESTION, EARLIER_ANSWER, (EARLIER_SUGGESTION,)),),
        last_turn_at=START - timedelta(minutes=5),
    )


def test_earlier_turns_never_reach_the_answer_model(make_settings: MakeSettings) -> None:
    store = MemoryConversationStore()
    store.sessions[(CONVERSATION, PRINCIPAL.object_id)] = open_session()
    fakes = Fakes(conversations=store)

    run_turn(make_settings(), fakes, FOLLOW_UP, conversation_id=CONVERSATION)

    [rewrite_prompt] = fakes.rewriter.prompts
    assert EARLIER_QUESTION in rewrite_prompt.message
    assert EARLIER_ANSWER in rewrite_prompt.message
    [answer_prompt] = fakes.generator.prompts
    answer_model_input = answer_prompt.instructions + answer_prompt.message
    assert EARLIER_QUESTION not in answer_model_input
    assert EARLIER_ANSWER not in answer_model_input
    assert EARLIER_SUGGESTION not in answer_model_input
    assert EARLIER_SUGGESTION not in rewrite_prompt.message
    assert REWRITTEN in answer_prompt.message


def test_session_is_not_shared_between_users(make_settings: MakeSettings) -> None:
    store = MemoryConversationStore()
    store.sessions[(CONVERSATION, PRINCIPAL.object_id)] = open_session()
    fakes = Fakes(conversations=store)
    settings = make_settings()

    run_turn(settings, fakes, FOLLOW_UP, OTHER_USER, conversation_id=CONVERSATION)

    assert fakes.rewriter.prompts == []
    assert [question for question, _ in fakes.retriever.searches] == [FOLLOW_UP]
    assert only_final(fakes).text == settings.user_texts.footer
    assert store.sessions[(CONVERSATION, PRINCIPAL.object_id)] == open_session()
    assert store.sessions[(CONVERSATION, OTHER_USER.object_id)] == Session(
        turns=(Turn(FOLLOW_UP, ANSWER),), last_turn_at=START
    )


def test_conversation_state_off_changes_nothing(make_settings: MakeSettings) -> None:
    settings = make_settings(conversation_state="off")
    fakes = Fakes(conversations=build_conversation_store(settings))
    service = make_service(settings, fakes)

    async def two_turns() -> None:
        await service.handle(PRINCIPAL, QUESTION, fakes.channel, CONVERSATION)
        await service.handle(PRINCIPAL, FOLLOW_UP, fakes.channel, CONVERSATION)

    asyncio.run(two_turns())

    assert fakes.rewriter.prompts == []
    assert [question for question, _ in fakes.retriever.searches] == [QUESTION, FOLLOW_UP]
    assert [final.text for final in fakes.channel.finals] == [settings.user_texts.footer] * 2
    assert len(fakes.audit.events) == 2
    for event in fakes.audit.events:
        assert (event.rewritten_question, event.rewrite_calls) == ("", None)
        assert (event.rewrite_tokens, event.timings.rewrite_ms) == (None, None)


def turn_endings() -> dict[str, Fakes]:
    return {
        "answered": Fakes(),
        "no_hits": Fakes(retriever=FakeRetriever(hits=())),
        "not_grounded": Fakes(generator=FakeGenerator(model_call("Twee maanden, zonder bron."))),
    }


@pytest.mark.parametrize("ending", ["answered", "no_hits", "not_grounded"])
def test_changed_question_is_shown_before_the_answer(
    make_settings: MakeSettings, ending: str
) -> None:
    store = MemoryConversationStore()
    store.sessions[(CONVERSATION, PRINCIPAL.object_id)] = open_session()
    fakes = turn_endings()[ending]
    fakes.conversations = store
    settings = make_settings()

    run_turn(settings, fakes, FOLLOW_UP, conversation_id=CONVERSATION)

    [searched] = [question for question, _ in fakes.retriever.searches]
    assert searched == REWRITTEN
    assert fakes.channel.deltas[0] == f"{settings.user_texts.question_as_read} {REWRITTEN}\n\n"


def test_suggested_follow_up_question_goes_on_as_asked_without_a_rewrite_call(
    make_settings: MakeSettings,
) -> None:
    suggestion = "Kan de proeftijd worden verlengd?"
    block = f"\n\n{FOLLOW_UP_MARKER}\n- {suggestion}"
    generator = FakeGenerator(model_call(ANSWER, block))
    fakes = Fakes(generator=generator, conversations=MemoryConversationStore())
    service = make_service(make_settings(), fakes)

    async def answer_then_click() -> None:
        await service.handle(PRINCIPAL, QUESTION, fakes.channel, CONVERSATION)
        await service.handle(PRINCIPAL, suggestion, fakes.channel, CONVERSATION)

    asyncio.run(answer_then_click())

    assert fakes.rewriter.prompts == []
    assert [question for question, _ in fakes.retriever.searches] == [QUESTION, suggestion]
    assert fakes.audit.events[1].rewritten_question == ""

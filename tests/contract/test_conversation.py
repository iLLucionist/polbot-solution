import asyncio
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
    Fakes,
    counted_ids,
    make_service,
    model_call,
    only_final,
    run_turn,
    ticking_clock,
)
from tests.fakes.embed_question import FakeEmbedder
from tests.fakes.generator import FakeGenerator
from tests.fakes.retriever import FakeRetriever
from tests.fakes.search_query_client import FakeSearchQueryClient

from polbot.conversation.memory_store import MemoryConversationStore
from polbot.conversation.session import Session, Turn
from polbot.generation.follow_up import FOLLOW_UP_MARKER
from polbot.generation.grounded_prompt import build_prompt
from polbot.main import build_conversation_store
from polbot.retrieval.search_retriever import SearchRetriever
from polbot.retrieval.security_filter import security_filter
from polbot.services.chat_service import ChatService
from polbot.settings import Settings

MakeSettings = Callable[..., Settings]

CONVERSATION = "c1"
FOLLOW_UP = "En bij een vast contract?"
EARLIER_QUESTION = "Hoeveel uur sabbaticalverlof mag ik opsparen?"
EARLIER_ANSWER = "Je mag maximaal 1.800 uur sabbaticalverlof opsparen."
EARLIER_SUGGESTION = "Hoe lang mag een sabbatical duren?"
OTHER_USER = PRINCIPAL.model_copy(update={"object_id": "00000000-0000-0000-0000-0000000000ee"})


def open_session() -> Session:
    return Session(
        turns=(Turn(EARLIER_QUESTION, EARLIER_ANSWER, (EARLIER_SUGGESTION,)),),
        last_turn_at=START - timedelta(minutes=5),
    )


def block(message: str, tag: str) -> str:
    return message.split(f"<{tag}>\n")[1].split(f"\n</{tag}>")[0]


def test_answer_model_gets_the_conversation_and_the_question_as_asked(
    make_settings: MakeSettings,
) -> None:
    store = MemoryConversationStore()
    store.sessions[(CONVERSATION, PRINCIPAL.object_id)] = open_session()
    fakes = Fakes(conversations=store)

    run_turn(make_settings(), fakes, FOLLOW_UP, conversation_id=CONVERSATION)

    [rewrite_prompt] = fakes.rewriter.prompts
    [answer_prompt] = fakes.generator.prompts
    answer_model_input = answer_prompt.instructions + answer_prompt.message
    assert block(answer_prompt.message, "conversation") == (
        f"Vraag: {EARLIER_QUESTION}\nAntwoord: {EARLIER_ANSWER}"
    )
    assert block(answer_prompt.message, "question") == FOLLOW_UP
    assert REWRITTEN not in answer_model_input
    assert [question for question, _ in fakes.retriever.searches] == [REWRITTEN]
    assert EARLIER_SUGGESTION not in answer_model_input
    assert EARLIER_SUGGESTION not in rewrite_prompt.message


def test_citation_number_of_an_earlier_answer_reaches_no_model(
    make_settings: MakeSettings,
) -> None:
    fakes = Fakes(conversations=MemoryConversationStore())
    service = make_service(make_settings(), fakes)

    async def two_turns() -> None:
        await service.handle(PRINCIPAL, QUESTION, fakes.channel, CONVERSATION)
        await service.handle(PRINCIPAL, FOLLOW_UP, fakes.channel, CONVERSATION)

    asyncio.run(two_turns())

    [rewrite_prompt] = fakes.rewriter.prompts
    second_answer_prompt = fakes.generator.prompts[1]
    conversation = block(second_answer_prompt.message, "conversation")
    assert conversation == f"Vraag: {QUESTION}\nAntwoord: {KEPT_ANSWER}"
    assert "[1]" not in rewrite_prompt.message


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
        turns=(Turn(FOLLOW_UP, KEPT_ANSWER),), last_turn_at=START
    )


def test_rewritten_question_carries_the_security_filter(make_settings: MakeSettings) -> None:
    store = MemoryConversationStore()
    store.sessions[(CONVERSATION, PRINCIPAL.object_id)] = open_session()
    fakes = Fakes(conversations=store)
    search = FakeSearchQueryClient()
    service = ChatService(
        make_settings(conversation_state="memory"),
        fakes.authorization,
        SearchRetriever(search, FakeEmbedder(), candidates=30),
        fakes.generator,
        rewriter=fakes.rewriter,
        conversations=store,
        source_links=fakes.source_links,
        audit=fakes.audit,
        now=ticking_clock(),
        new_id=counted_ids(),
    )

    asyncio.run(service.handle(PRINCIPAL, FOLLOW_UP, fakes.channel, CONVERSATION))

    assert [(query["search_text"], query["filter"]) for query in search.queries] == [
        (REWRITTEN, security_filter(("all-employees",)))
    ]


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
    assert fakes.generator.prompts == [
        build_prompt(settings.grounded_prompt, question, HITS) for question in (QUESTION, FOLLOW_UP)
    ]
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

import asyncio
import logging
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import cast

import pytest
from microsoft_teams.api import ActivityBase, MessageActivity
from microsoft_teams.apps import ActivityContext
from tests.chat_turn import ANSWER, PRINCIPAL, QUESTION, REWRITTEN, Fakes, run_turn
from tests.contract.test_chat_turn import FOLLOW_UPS, TURNS, with_follow_up_block
from tests.contract.test_conversation import CONVERSATION, FOLLOW_UP, open_session
from tests.fakes.retriever import FakeRetriever
from tests.fakes.source_link_provider import FakeSourceLinkProvider
from tests.teams_turn import context, make_adapter, message

from polbot.channels.teams.adapter import log_activity
from polbot.conversation.memory_store import MemoryConversationStore
from polbot.log_config import REQUEST_LOGGERS, TEAMS_SDK_LOGGER, configure_logging
from polbot.retrieval.retriever import Hit
from polbot.settings import Settings

MakeSettings = Callable[..., Settings]

# Text that must never reach a log line: the question, the answer, the follow-up
# questions and the marker of a read link.
FORBIDDEN = (QUESTION, ANSWER, *FOLLOW_UPS, FakeSourceLinkProvider.READ_LINK_MARKER)


class QuestionInErrorRetriever(FakeRetriever):
    """Fails with an error whose message holds the question, as a library error might."""

    async def search(self, question: str, entitlements: tuple[str, ...]) -> tuple[Hit, ...]:
        self.searches.append((question, entitlements))
        raise RuntimeError(f"search failed for: {question}")


@dataclass
class PassingContext:
    """The context the logging middleware sees: the activity, and a next step that does nothing."""

    activity: MessageActivity

    async def next(self) -> None:
        pass


@pytest.fixture
def restore_logging() -> Iterator[None]:
    loggers = [logging.getLogger(name) for name in ["", TEAMS_SDK_LOGGER, *REQUEST_LOGGERS]]
    saved = [(logger, logger.level, list(logger.filters)) for logger in loggers]
    yield
    for logger, level, filters in saved:
        logger.setLevel(level)
        logger.filters[:] = filters


def test_no_question_or_answer_text_in_logs(
    make_settings: MakeSettings, caplog: pytest.LogCaptureFixture
) -> None:
    settings = make_settings(turn_timeout_seconds=1)
    error_turn = Fakes(retriever=QuestionInErrorRetriever())
    teams = make_adapter(make_settings(turn_execution="inline"), Fakes())

    async def teams_turn() -> None:
        activity = message()
        await log_activity(cast(ActivityContext[ActivityBase], PassingContext(activity)))
        await teams.handler(context(activity))

    with caplog.at_level(logging.DEBUG):
        for make_turn in TURNS.values():
            turn = with_follow_up_block(make_turn())
            run_turn(settings, turn.fakes, turn.question, turn.principal)
        run_turn(settings, error_turn)
        asyncio.run(teams_turn())

    assert "failed: dependency_error (RuntimeError at" in caplog.text
    assert [text for text in FORBIDDEN if text in caplog.text] == []


def test_rewritten_question_is_not_in_logs(
    make_settings: MakeSettings, caplog: pytest.LogCaptureFixture
) -> None:
    settings = make_settings(conversation_state="memory")
    turns = [Fakes(), Fakes(retriever=QuestionInErrorRetriever())]
    for fakes in turns:
        store = MemoryConversationStore()
        store.sessions[(CONVERSATION, PRINCIPAL.object_id)] = open_session()
        fakes.conversations = store

    with caplog.at_level(logging.DEBUG):
        for fakes in turns:
            run_turn(settings, fakes, FOLLOW_UP, conversation_id=CONVERSATION)

    assert [fakes.retriever.searches[0][0] for fakes in turns] == [REWRITTEN, REWRITTEN]
    assert "failed: dependency_error (RuntimeError at" in caplog.text
    assert REWRITTEN not in caplog.text


def test_sdk_log_level_is_not_debug_in_container_app(
    make_settings: MakeSettings, restore_logging: None
) -> None:
    settings = make_settings(log_level="DEBUG", container_app_name="ca-made-up")

    configure_logging(settings)

    activity_logger = logging.getLogger("microsoft_teams.apps.app_process")
    assert not activity_logger.isEnabledFor(logging.DEBUG)
    assert activity_logger.isEnabledFor(logging.INFO)

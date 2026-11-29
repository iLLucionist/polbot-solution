"""Test set-up of one turn: a `ChatService` on the fakes, with a ticking clock and counted IDs."""

import asyncio
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from itertools import count

from tests.fakes.audit_sink import FakeAuditSink
from tests.fakes.authorization_service import FakeAuthorizationService
from tests.fakes.generator import FakeGenerator
from tests.fakes.response_channel import FakeResponseChannel
from tests.fakes.retriever import FakeRetriever
from tests.fakes.source_link_provider import FakeSourceLinkProvider

from polbot.auth.access import AccessGranted
from polbot.auth.principal import Principal
from polbot.conversation.store import ConversationStore
from polbot.generation.generator import EndStatus, GenerationEnd, GenerationEvent, TextDelta
from polbot.retrieval.retriever import Hit
from polbot.services.chat_service import ChatService
from polbot.services.response_channel import FinalAnswer
from polbot.settings import Settings
from polbot_contracts.audit_event import AuditEvent, TokenCounts
from polbot_contracts.chunk import Chunk

START = datetime(2026, 11, 28, 9, 30, tzinfo=UTC)
TICK_MS = 100
QUESTION = "Hoe lang duurt de proeftijd?"
PRINCIPAL = Principal(
    tenant_id="00000000-0000-0000-0000-00000000000b",
    object_id="00000000-0000-0000-0000-00000000000c",
    auth_source="teams_activity",
    channel="teams_personal",
)

# Two hits: the first has no source_url, so its link is a read link; the second has one.
CAO = Chunk(
    id="cao-19",
    source_id="cao",
    title="CAO",
    section="2.5 Proeftijd",
    page=None,
    content="De proeftijd duurt twee maanden.",
    source_url=None,
    source_file="cao/cao.docx",
    access=("all-employees",),
    corpus_commit="abc1234",
)
VERLOF = Chunk(
    id="verlof-4",
    source_id="verlof",
    title="Verlofregeling",
    section=None,
    page=4,
    content="Een medewerker heeft recht op 25 verlofdagen.",
    source_url="https://intranet.example/verlof",
    source_file="verlof/verlof.pdf",
    access=("all-employees",),
    corpus_commit="abc1234",
)
HITS = (Hit(chunk=CAO, score=0.03), Hit(chunk=VERLOF, score=0.02))
TOKENS = TokenCounts(input_tokens=3000, output_tokens=400, reasoning_tokens=150)


def model_call(
    *texts: str, status: EndStatus = "completed", category: str | None = None
) -> tuple[GenerationEvent, ...]:
    """Return the events of a model call: the texts as deltas, then the end with `status`."""
    end = GenerationEnd(status=status, content_filter_category=category, tokens=TOKENS)
    return (*(TextDelta(text) for text in texts), end)


ANSWER = "De proeftijd duurt twee maanden [1]."
KEPT_ANSWER = "De proeftijd duurt twee maanden."  # as a session keeps it: without the number
ANSWER_CALL = model_call("De proeftijd duurt ", "twee maanden [1].")


def rewrite_call(
    question: str, refers: bool = True, subject: str = ""
) -> tuple[GenerationEvent, ...]:
    """Return the events of a rewrite call with `question` as its standalone question."""
    text = json.dumps(
        {
            "refers_to_conversation": refers,
            "subject": subject,
            "user_facts": [],
            "standalone_question": question,
        }
    )
    return model_call(text)


REWRITTEN = "Hoe lang duurt de proeftijd bij een vast contract?"


@dataclass
class Fakes:
    """The fake ports of one turn; by default they give an answered turn."""

    authorization: FakeAuthorizationService = field(
        default_factory=lambda: FakeAuthorizationService(AccessGranted(("all-employees",)))
    )
    retriever: FakeRetriever = field(default_factory=lambda: FakeRetriever(hits=HITS))
    generator: FakeGenerator = field(default_factory=lambda: FakeGenerator(ANSWER_CALL))
    rewriter: FakeGenerator = field(default_factory=lambda: FakeGenerator(rewrite_call(REWRITTEN)))
    conversations: ConversationStore | None = None
    source_links: FakeSourceLinkProvider = field(default_factory=FakeSourceLinkProvider)
    audit: FakeAuditSink = field(default_factory=FakeAuditSink)
    channel: FakeResponseChannel = field(default_factory=FakeResponseChannel)


def ticking_clock() -> Callable[[], datetime]:
    """Return a clock that starts at `START` and moves `TICK_MS` on with every reading."""
    ticks = count()
    return lambda: START + timedelta(milliseconds=TICK_MS * next(ticks))


def counted_ids() -> Callable[[], str]:
    """Return an ID generator that gives id-1, id-2 and so on."""
    numbers = count(1)
    return lambda: f"id-{next(numbers)}"


def make_service(settings: Settings, fakes: Fakes) -> ChatService:
    """Return a `ChatService` on the fakes, with a ticking clock and counted IDs."""
    return ChatService(
        settings,
        fakes.authorization,
        fakes.retriever,
        fakes.generator,
        rewriter=fakes.rewriter,
        conversations=fakes.conversations,
        source_links=fakes.source_links,
        audit=fakes.audit,
        now=ticking_clock(),
        new_id=counted_ids(),
    )


def run_turn(
    settings: Settings,
    fakes: Fakes,
    question: str = QUESTION,
    principal: Principal = PRINCIPAL,
    conversation_id: str | None = None,
) -> str:
    """Run one turn of a `ChatService` on the fakes and return what `handle` returns."""
    service = make_service(settings, fakes)
    return asyncio.run(service.handle(principal, question, fakes.channel, conversation_id))


def only_final(fakes: Fakes) -> FinalAnswer:
    """Return the one final answer the channel was asked to deliver; fail when there is not one."""
    [final] = fakes.channel.final_attempts
    return final


def only_event(fakes: Fakes) -> AuditEvent:
    """Return the one audit event of the turn; fail when there is not exactly one."""
    [event] = fakes.audit.events
    return event

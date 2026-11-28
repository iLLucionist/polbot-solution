import asyncio

import pytest
from tests.fakes.audit_sink import FakeAuditSink
from tests.fakes.authorization_service import FakeAuthorizationService
from tests.fakes.entitlement_resolver import FakeEntitlementResolver
from tests.fakes.generator import FakeGenerator
from tests.fakes.response_channel import FakeResponseChannel
from tests.fakes.retriever import FakeRetriever
from tests.fakes.source_link_provider import FakeSourceLinkProvider

from polbot.audit.sink import AuditSink
from polbot.auth.access import (
    AccessDenied,
    AccessGranted,
    AuthorizationService,
    EntitlementResolver,
)
from polbot.auth.principal import Principal
from polbot.generation.generator import (
    GenerationEnd,
    GenerationError,
    GenerationEvent,
    Generator,
    Prompt,
    TextDelta,
)
from polbot.retrieval.retriever import Hit, RetrievalError, Retriever
from polbot.retrieval.source_link import SourceLinkError, SourceLinkProvider
from polbot.services.response_channel import DeliveryError, FinalAnswer, ResponseChannel
from polbot_contracts.chunk import Chunk

PRINCIPAL = Principal(
    tenant_id="00000000-0000-0000-0000-00000000000b",
    object_id="00000000-0000-0000-0000-00000000000c",
    auth_source="teams_activity",
    channel="teams_personal",
)
CHUNK = Chunk(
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
PROMPT = Prompt(instructions="Antwoord alleen uit de fragmenten.", message="[1] ...")
END = GenerationEnd(status="completed", content_filter_category=None, tokens=None)
FINAL = FinalAnswer(
    text="Geen toegang.",
    citations=(),
    outcome="unauthorized",
    outcome_reason="not_on_allowlist",
    replaces_streamed_text=False,
)


async def collect(generator: Generator) -> list[GenerationEvent]:
    return [event async for event in generator.stream(PROMPT)]


def test_principal_refuses_unknown_channel() -> None:
    with pytest.raises(ValueError, match="channel"):
        Principal.model_validate(PRINCIPAL.model_dump() | {"channel": "librechat"})


def test_fake_entitlement_resolver_returns_its_access() -> None:
    resolver: EntitlementResolver = FakeEntitlementResolver(AccessDenied("other_tenant"))

    access = asyncio.run(resolver.resolve(PRINCIPAL))

    assert access == AccessDenied("other_tenant")


def test_fake_authorization_service_returns_its_access() -> None:
    service: AuthorizationService = FakeAuthorizationService(AccessGranted(("all-employees",)))

    access = asyncio.run(service.authorize(PRINCIPAL))

    assert access == AccessGranted(("all-employees",))


def test_fake_retriever_records_the_entitlements_of_each_search() -> None:
    fake = FakeRetriever(hits=(Hit(chunk=CHUNK, score=0.03),))
    retriever: Retriever = fake

    hits = asyncio.run(retriever.search("proeftijd", ("all-employees",)))

    assert hits == (Hit(chunk=CHUNK, score=0.03),)
    assert fake.searches == [("proeftijd", ("all-employees",))]


def test_fake_retriever_can_fail() -> None:
    retriever: Retriever = FakeRetriever(fails=True)

    with pytest.raises(RetrievalError):
        asyncio.run(retriever.search("proeftijd", ("all-employees",)))


def test_fake_generator_streams_its_events() -> None:
    events = (TextDelta("De proeftijd "), TextDelta("duurt twee maanden [1]."), END)
    generator: Generator = FakeGenerator(events)

    streamed = asyncio.run(collect(generator))

    assert streamed == list(events)


def test_fake_generator_fails_after_the_given_events() -> None:
    generator: Generator = FakeGenerator((TextDelta("De "), END), fails_after=1)

    with pytest.raises(GenerationError):
        asyncio.run(collect(generator))


def test_fake_audit_sink_implements_the_port_and_starts_empty() -> None:
    fake = FakeAuditSink()

    sink: AuditSink = fake

    assert sink is fake and fake.events == []


def test_fake_source_link_provider_marks_a_read_link() -> None:
    provider: SourceLinkProvider = FakeSourceLinkProvider()

    link = asyncio.run(provider.link(CHUNK))

    assert FakeSourceLinkProvider.READ_LINK_MARKER in link


def test_fake_source_link_provider_prefers_source_url() -> None:
    provider: SourceLinkProvider = FakeSourceLinkProvider()
    chunk = CHUNK.model_copy(update={"source_url": "https://intranet.example/cao"})

    link = asyncio.run(provider.link(chunk))

    assert link == "https://intranet.example/cao"


def test_fake_source_link_provider_can_fail() -> None:
    provider: SourceLinkProvider = FakeSourceLinkProvider(fails=True)

    with pytest.raises(SourceLinkError):
        asyncio.run(provider.link(CHUNK))


def test_fake_response_channel_returns_a_receipt_per_final_answer() -> None:
    fake = FakeResponseChannel()
    channel: ResponseChannel = fake

    receipt = asyncio.run(channel.send_final(FINAL))

    assert receipt.message_id == "fake-message-1"
    assert fake.finals == [FINAL]


def test_fake_response_channel_fails_on_the_operations_it_is_told() -> None:
    channel: ResponseChannel = FakeResponseChannel(fails_on=frozenset({"send_final"}))

    with pytest.raises(DeliveryError):
        asyncio.run(channel.send_final(FINAL))

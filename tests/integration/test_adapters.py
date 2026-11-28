from datetime import UTC, datetime
from urllib.parse import urlsplit, urlunsplit

import httpx
import pytest
from tests.integration.conftest import run_with_clients

from polbot.azure_clients import AzureClients
from polbot.generation.generator import GenerationEnd, GenerationEvent, Prompt, TextDelta
from polbot.generation.model_adapter import ResponsesGenerator
from polbot.retrieval.blob_source_links import BlobSourceLinkProvider
from polbot.retrieval.retriever import Hit
from polbot.retrieval.search_retriever import SearchRetriever, question_embedder
from polbot.settings import Settings

pytestmark = pytest.mark.integration

QUESTION = "Hoe lang duurt de proeftijd?"


def search(settings: Settings, entitlements: tuple[str, ...]) -> tuple[Hit, ...]:
    async def use(clients: AzureClients) -> tuple[Hit, ...]:
        embed = question_embedder(
            clients.model, settings.embedding_deployment_name, settings.embedding_dimensions
        )
        retriever = SearchRetriever(clients.search, embed, settings.search_candidates)
        return await retriever.search(QUESTION, entitlements)

    return run_with_clients(settings, use)


def read_link_of_first_published_hit(settings: Settings) -> str:
    async def use(clients: AzureClients) -> str:
        embed = question_embedder(
            clients.model, settings.embedding_deployment_name, settings.embedding_dimensions
        )
        hits = await SearchRetriever(clients.search, embed, settings.search_candidates).search(
            QUESTION, ("all-employees",)
        )
        published = next(hit.chunk for hit in hits if hit.chunk.source_url is None)
        links = BlobSourceLinkProvider(
            clients.storage, settings.source_link_ttl_hours, lambda: datetime.now(UTC)
        )
        return await links.link(published)

    return run_with_clients(settings, use)


def test_search_finds_hits_with_the_security_filter(settings: Settings) -> None:
    hits = search(settings, ("all-employees",))

    assert hits
    assert all("all-employees" in hit.chunk.access for hit in hits)


def test_search_with_an_unknown_entitlement_finds_nothing(settings: Settings) -> None:
    hits = search(settings, ("no-such-entitlement",))

    assert hits == ()


def test_model_streams_text_then_completed_with_tokens(settings: Settings) -> None:
    prompt = Prompt(instructions="Antwoord met één woord.", message="Zeg OK.")

    async def use(clients: AzureClients) -> list[GenerationEvent]:
        generator = ResponsesGenerator(
            clients.model,
            settings.chat_deployment_name,
            settings.max_output_tokens,
            settings.reasoning_effort,
        )
        return [event async for event in generator.stream(prompt)]

    events = run_with_clients(settings, use)

    end = events[-1]
    assert any(isinstance(event, TextDelta) for event in events)
    assert isinstance(end, GenerationEnd)
    assert end.status == "completed"
    assert end.tokens is not None


def test_read_link_opens_the_blob(settings: Settings) -> None:
    link = read_link_of_first_published_hit(settings)

    response = httpx.get(link, headers={"Range": "bytes=0-0"})

    assert response.status_code == 206


def test_blob_without_the_signature_is_refused(settings: Settings) -> None:
    link = read_link_of_first_published_hit(settings)
    unsigned = urlunsplit(urlsplit(link)._replace(query="", fragment=""))

    response = httpx.get(unsigned, headers={"Range": "bytes=0-0"})

    assert response.status_code not in (200, 206)

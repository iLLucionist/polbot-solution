import asyncio
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from tests.fakes.delegation_key_client import FakeDelegationKeyClient

from polbot.retrieval.blob_source_links import BlobSourceLinkProvider, read_link
from polbot.retrieval.source_link import SourceLinkError
from polbot_contracts.chunk import Chunk

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)


def chunk(
    source_file: str = "cao/cao.pdf", page: int | None = 3, source_url: str | None = None
) -> Chunk:
    return Chunk(
        id="cao-1",
        source_id="cao",
        title="Cao",
        section="Proeftijd",
        page=page,
        content="De proeftijd duurt twee maanden.",
        source_url=source_url,
        source_file=source_file,
        access=("all-employees",),
        corpus_commit="abc1234",
    )


def provider(client: FakeDelegationKeyClient) -> BlobSourceLinkProvider:
    return BlobSourceLinkProvider(client, ttl_hours=24, now=lambda: NOW)


def test_source_url_is_the_link_without_a_key() -> None:
    client = FakeDelegationKeyClient()

    link = asyncio.run(provider(client).link(chunk(source_url="https://intranet.example/cao")))

    assert link == "https://intranet.example/cao"
    assert client.key_requests == []


def test_read_link_points_at_the_published_blob() -> None:
    link = asyncio.run(provider(FakeDelegationKeyClient()).link(chunk(page=None)))

    assert urlsplit(link).path == "/sources/abc1234/cao/cao.pdf"
    assert urlsplit(link).netloc == "stmadeup.blob.core.windows.net"


def test_read_link_only_reads_and_expires_after_the_ttl() -> None:
    link = asyncio.run(provider(FakeDelegationKeyClient()).link(chunk(page=None)))

    query = parse_qs(urlsplit(link).query)
    assert query["sp"] == ["r"]
    assert query["sr"] == ["b"]
    assert query["se"] == ["2026-11-29T12:00:00Z"]


def test_delegation_key_lasts_as_long_as_the_link() -> None:
    client = FakeDelegationKeyClient()

    asyncio.run(provider(client).link(chunk()))

    assert client.key_requests == [(NOW, NOW + timedelta(hours=24))]


def test_pdf_link_opens_at_the_cited_page() -> None:
    link = asyncio.run(provider(FakeDelegationKeyClient()).link(chunk(page=3)))

    assert link.endswith("#page=3")


def test_docx_link_has_no_page() -> None:
    link = asyncio.run(provider(FakeDelegationKeyClient()).link(chunk("cao/cao.docx", page=3)))

    assert "#page" not in link


def test_pdf_link_without_page_has_no_page() -> None:
    link = asyncio.run(provider(FakeDelegationKeyClient()).link(chunk(page=None)))

    assert "#page" not in link


def test_file_name_with_a_space_is_encoded() -> None:
    link = read_link(
        "https://st.blob.core.windows.net/sources", "abc/Verlof regeling.pdf", "sig=x", None
    )

    assert link == "https://st.blob.core.windows.net/sources/abc/Verlof%20regeling.pdf?sig=x"


def test_refused_key_gives_source_link_error() -> None:
    with pytest.raises(SourceLinkError):
        asyncio.run(provider(FakeDelegationKeyClient(fails=True)).link(chunk()))

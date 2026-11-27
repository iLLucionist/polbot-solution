"""Index the corpus: index schema, rebuild the index, upload, verify the count (design §13.2)."""

import logging
import time
from collections.abc import Callable, Sequence
from functools import partial
from itertools import batched
from pathlib import Path

import openai
from azure.core.exceptions import HttpResponseError
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient

# The SDK leaves `**kw` of SimpleField and SearchableField and the documents of
# upload_documents untyped; pyright strict reports each, so those three lines say so.
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    SearchableField,  # pyright: ignore[reportUnknownVariableType]
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SimpleField,  # pyright: ignore[reportUnknownVariableType]
    VectorSearch,
    VectorSearchProfile,
)

from polbot_contracts.chunk import Chunk
from polbot_contracts.index_document import IndexDocument
from polbot_corpus.discover import CorpusError
from polbot_corpus.embed import EmbedTexts, embed_chunks
from polbot_corpus.retry import call_with_retry

logger = logging.getLogger(__name__)

VECTOR_ALGORITHM = "content-vector-hnsw"
VECTOR_PROFILE = "content-vector-profile"

# 64 texts of about 600 tokens stay far below the 300,000 tokens one embedding request takes.
EMBED_BATCH_SIZE = 64
# 100 documents with 3072 floats each stay below the 16 MB of one indexing request.
UPLOAD_BATCH_SIZE = 100

# A role that was just granted can take 5 to 10 minutes to work (design §7.2, §12.4).
REFUSED_ATTEMPTS = 10
REFUSED_DELAY_SECONDS = 60

# The document count of Search follows an upload after a few seconds.
COUNT_ATTEMPTS = 30
COUNT_DELAY_SECONDS = 2


def index_definition(name: str, analyzer: str, dimensions: int) -> SearchIndex:
    """Return the Search index of design §13.4, one field per attribute of `IndexDocument`.

    Args:
        name: The index name, `searchIndexName`.
        analyzer: The analyzer of `content` and `title`, `searchAnalyzer`.
        dimensions: The length of `content_vector`, `embeddingDimensions`.
    """
    # The text fields; only access is filtered on, by the security filter (design §5.2).
    string = SearchFieldDataType.STRING
    fields = [
        SimpleField(name="id", type=string, key=True),
        SimpleField(name="source_id", type=string),
        SearchableField(name="title", analyzer_name=analyzer),
        SimpleField(name="section", type=string),
        SimpleField(name="page", type=SearchFieldDataType.INT32),
        SearchableField(name="content", analyzer_name=analyzer),
        SearchField(
            name="content_vector",
            type=SearchFieldDataType.Collection(SearchFieldDataType.SINGLE),
            searchable=True,
            retrievable=False,
            vector_search_dimensions=dimensions,
            vector_search_profile_name=VECTOR_PROFILE,
        ),
        SimpleField(name="source_url", type=string),
        SimpleField(name="source_file", type=string),
        SimpleField(name="access", type=SearchFieldDataType.Collection(string), filterable=True),
        SimpleField(name="corpus_commit", type=string),
    ]

    # One vector profile on the default HNSW algorithm.
    vector_search = VectorSearch(
        algorithms=[HnswAlgorithmConfiguration(name=VECTOR_ALGORITHM)],
        profiles=[
            VectorSearchProfile(name=VECTOR_PROFILE, algorithm_configuration_name=VECTOR_ALGORITHM)
        ],
    )
    return SearchIndex(name=name, fields=fields, vector_search=vector_search)


def is_refused(error: Exception) -> bool:
    """Return whether Search or the model refused a call with 401 or 403, as before a role works."""
    if isinstance(error, HttpResponseError | openai.APIStatusError):
        return error.status_code in (401, 403)
    return False


def read_chunks(path: Path) -> list[Chunk]:
    """Read the chunks from `corpus.jsonl`, one chunk per line."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [Chunk.model_validate_json(line) for line in lines]


def rebuild_index(client: SearchIndexClient, definition: SearchIndex) -> None:
    """Delete the index with its documents, when it exists, and create it anew (design §13.2)."""
    client.delete_index(definition.name)
    client.create_index(definition)


def upload_documents(client: SearchClient, documents: Sequence[IndexDocument]) -> None:
    """Upload the documents in batches.

    Raises:
        CorpusError: naming the ID of every document Search did not take.
    """
    failed: list[str] = []
    for batch in batched(documents, UPLOAD_BATCH_SIZE):
        payload = [document.model_dump(mode="json") for document in batch]
        results = client.upload_documents(payload)  # pyright: ignore[reportUnknownMemberType]
        failed += [result.key for result in results if not result.succeeded]
    if failed:
        raise CorpusError([f"upload: Search did not take {', '.join(failed)}"])


def wait_for_count(
    count: Callable[[], int], expected: int, sleep: Callable[[float], None] = time.sleep
) -> int:
    """Return the document count once it equals `expected`, read again while it lags.

    Raises:
        CorpusError: if the count still differs after the last attempt.
    """
    for _ in range(COUNT_ATTEMPTS - 1):
        actual = count()
        if actual == expected:
            return actual
        sleep(COUNT_DELAY_SECONDS)
    actual = count()
    if actual != expected:
        raise CorpusError([f"count: the index holds {actual} documents, corpus.jsonl {expected}"])
    return actual


def index_corpus(
    chunks: Sequence[Chunk],
    definition: SearchIndex,
    embed: EmbedTexts,
    index_client: SearchIndexClient,
    search_client: SearchClient,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    """Embed the chunks, rebuild the index, upload the documents and return the verified count."""
    retry = partial(
        call_with_retry,
        is_refused=is_refused,
        attempts=REFUSED_ATTEMPTS,
        delay_seconds=REFUSED_DELAY_SECONDS,
        sleep=sleep,
    )

    # Embed first: if the model fails, the old index stays as it was.
    documents = retry(partial(embed_chunks, chunks, embed, EMBED_BATCH_SIZE))
    logger.info("embed: %d chunks", len(documents))

    # Rebuild on the same name, then fill it (design §13.2, "Regels").
    retry(partial(rebuild_index, index_client, definition))
    logger.info("index %s: created", definition.name)
    upload_documents(search_client, documents)
    logger.info("upload: %d documents", len(documents))
    return wait_for_count(search_client.get_document_count, len(chunks), sleep)

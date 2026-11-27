"""Embed the chunks in batches: each chunk becomes an index document with its vector (§13.2)."""

from collections.abc import Callable, Sequence
from itertools import batched

from openai import OpenAI

from polbot_contracts.chunk import Chunk
from polbot_contracts.index_document import IndexDocument

# Embed a list of texts; one vector per text, in the same order.
EmbedTexts = Callable[[Sequence[str]], list[list[float]]]


def embed_chunks(
    chunks: Sequence[Chunk], embed: EmbedTexts, batch_size: int
) -> list[IndexDocument]:
    """Return one index document per chunk, embedding the contents `batch_size` at a time."""
    documents: list[IndexDocument] = []
    for batch in batched(chunks, batch_size):
        vectors = embed([chunk.content for chunk in batch])
        documents += [
            IndexDocument.model_validate({**chunk.model_dump(), "content_vector": vector})
            for chunk, vector in zip(batch, vectors, strict=True)
        ]
    return documents


def openai_embedder(client: OpenAI, deployment: str, dimensions: int) -> EmbedTexts:
    """Return a function that embeds texts with one deployment through the v1 API of Azure OpenAI.

    The v1 API takes the deployment name as the model. `dimensions` comes from config,
    so the vectors always fit the index.
    """

    def embed(texts: Sequence[str]) -> list[list[float]]:
        """Return the vectors of `texts` from one call to the deployment."""
        response = client.embeddings.create(
            model=deployment, input=list(texts), dimensions=dimensions
        )
        return [item.embedding for item in response.data]

    return embed

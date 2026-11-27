from collections.abc import Sequence

from polbot_contracts.chunk import Chunk
from polbot_corpus.embed import embed_chunks


def make_chunk(number: int) -> Chunk:
    return Chunk(
        id=f"cao-{number}",
        source_id="cao",
        title="CAO",
        section="Proeftijd",
        page=None,
        content=f"tekst {number}",
        source_url=None,
        source_file="cao/cao.docx",
        access=("all-employees",),
        corpus_commit="e781d50",
    )


class FakeEmbedder:
    def __init__(self) -> None:
        self.batches: list[list[str]] = []

    def __call__(self, texts: Sequence[str]) -> list[list[float]]:
        self.batches.append(list(texts))
        return [[float(len(text)), 0.5] for text in texts]


def test_chunks_are_embedded_in_batches_of_the_given_size() -> None:
    chunks = [make_chunk(number) for number in range(1, 6)]
    embed = FakeEmbedder()

    embed_chunks(chunks, embed, batch_size=2)

    assert [len(batch) for batch in embed.batches] == [2, 2, 1]


def test_each_document_keeps_its_chunk_fields_and_gets_the_vector_of_its_content() -> None:
    chunks = [make_chunk(1), make_chunk(22)]

    documents = embed_chunks(chunks, FakeEmbedder(), batch_size=10)

    assert [document.id for document in documents] == ["cao-1", "cao-22"]
    assert [document.content_vector for document in documents] == [(7.0, 0.5), (8.0, 0.5)]
    assert documents[1].model_dump(exclude={"content_vector"}) == chunks[1].model_dump()

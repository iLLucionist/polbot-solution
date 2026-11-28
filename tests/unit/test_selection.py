from polbot.retrieval.retriever import Hit
from polbot.retrieval.selection import select_hits
from polbot_contracts.chunk import Chunk


def hit(source_id: str, number: int, score: float) -> Hit:
    chunk = Chunk(
        id=f"{source_id}-{number}",
        source_id=source_id,
        title=source_id,
        section=None,
        page=None,
        content="tekst",
        source_url=None,
        source_file=f"{source_id}/{source_id}.docx",
        access=("all-employees",),
        corpus_commit="abc1234",
    )
    return Hit(chunk=chunk, score=score)


def ids(hits: tuple[Hit, ...]) -> list[str]:
    return [h.chunk.id for h in hits]


def test_selection_keeps_the_best_top_k_in_search_order() -> None:
    hits = (hit("cao", 1, 0.9), hit("verlof", 1, 0.8), hit("reis", 1, 0.7))

    chosen = select_hits(hits, top_k=2, max_chunks_per_source=3)

    assert ids(chosen) == ["cao-1", "verlof-1"]


def test_one_document_takes_at_most_its_maximum() -> None:
    hits = (hit("cao", 1, 0.9), hit("cao", 2, 0.8), hit("cao", 3, 0.7), hit("verlof", 1, 0.6))

    chosen = select_hits(hits, top_k=3, max_chunks_per_source=2)

    assert ids(chosen) == ["cao-1", "cao-2", "verlof-1"]


def test_fewer_hits_than_top_k_are_all_kept() -> None:
    hits = (hit("cao", 1, 0.9),)

    chosen = select_hits(hits, top_k=8, max_chunks_per_source=3)

    assert ids(chosen) == ["cao-1"]


def test_zero_hits_select_nothing() -> None:
    chosen = select_hits((), top_k=8, max_chunks_per_source=3)

    assert chosen == ()

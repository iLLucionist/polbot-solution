from polbot.retrieval.fusion import fuse_by_rank
from polbot.retrieval.retriever import Hit
from polbot_contracts.chunk import Chunk


def hit(chunk_id: str, score: float = 0.5) -> Hit:
    chunk = Chunk(
        id=chunk_id,
        source_id="cao",
        title="Cao",
        section=None,
        page=None,
        content="tekst",
        source_url=None,
        source_file="cao/cao.docx",
        access=("all-employees",),
        corpus_commit="abc1234",
    )
    return Hit(chunk=chunk, score=score)


def ids(hits: tuple[Hit, ...]) -> list[str]:
    return [h.chunk.id for h in hits]


def test_chunk_in_two_lists_ranks_first() -> None:
    lists = [(hit("a"), hit("b")), (hit("c"), hit("b"))]

    fused = fuse_by_rank(lists)

    assert ids(fused) == ["b", "a", "c"]
    assert fused[0].score == 1 / 62 + 1 / 62


def test_tie_goes_to_the_earlier_list() -> None:
    lists = [(hit("a"),), (hit("c"),)]

    fused = fuse_by_rank(lists)

    assert ids(fused) == ["a", "c"]

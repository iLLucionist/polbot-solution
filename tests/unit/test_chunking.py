from polbot_corpus.chunking import chunk_blocks
from polbot_corpus.models import Block


def count_words(text: str) -> int:
    return len(text.split())


def salary_table(rows: int) -> Block:
    lines = tuple(f"Trede: P{n} · Schaal 1: {2000 + n} · Schaal 2: {3000 + n}" for n in range(rows))
    return Block("Salarishuis", lines, is_table=True)


def test_small_section_is_one_chunk_with_its_heading() -> None:
    blocks = [Block("Proeftijd", ("Twee maanden.",)), Block("Proeftijd", ("Schriftelijk.",))]

    chunks = chunk_blocks(blocks, size=50, overlap=5, count_tokens=count_words)

    assert [chunk.content for chunk in chunks] == ["Proeftijd\nTwee maanden.\nSchriftelijk."]


def test_chunk_never_spans_two_headings() -> None:
    blocks = [Block("Proeftijd", ("Twee maanden.",)), Block("Opzegging", ("Een maand.",))]

    chunks = chunk_blocks(blocks, size=50, overlap=5, count_tokens=count_words)

    assert [chunk.section for chunk in chunks] == ["Proeftijd", "Opzegging"]


def test_long_paragraph_is_cut_between_sentences_with_overlap() -> None:
    sentences = " ".join(f"Zin {n} heeft vijf woorden." for n in range(10))
    blocks = [Block(None, (sentences,))]

    chunks = chunk_blocks(blocks, size=20, overlap=5, count_tokens=count_words)

    assert chunks[0].content.endswith("Zin 3 heeft vijf woorden.")
    assert chunks[1].content.startswith("Zin 3 heeft vijf woorden. Zin 4")


def test_table_that_fits_stays_in_one_chunk() -> None:
    blocks = [Block("Salarishuis", ("Inleiding " * 30,)), salary_table(rows=4)]

    chunks = chunk_blocks(blocks, size=40, overlap=4, count_tokens=count_words)

    assert [chunk.content.count("Trede:") for chunk in chunks] == [0, 4]


def test_table_is_cut_only_between_rows() -> None:
    table = salary_table(rows=12)

    chunks = chunk_blocks([table], size=40, overlap=12, count_tokens=count_words)

    rows = [line for chunk in chunks for line in chunk.content.splitlines()[1:]]
    assert len(chunks) > 1
    assert set(rows) == set(table.lines)


def test_table_overlap_is_whole_rows() -> None:
    table = salary_table(rows=12)

    chunks = chunk_blocks([table], size=40, overlap=12, count_tokens=count_words)

    first, second = (chunk.content.splitlines()[1:] for chunk in chunks[:2])
    assert second[0] == first[-1]


def test_chunk_page_is_where_it_starts() -> None:
    blocks = [Block(None, ("Een twee drie.",), page=3), Block(None, ("Vier vijf.",), page=4)]

    chunks = chunk_blocks(blocks, size=50, overlap=5, count_tokens=count_words)

    assert [(chunk.page, chunk.content) for chunk in chunks] == [(3, "Een twee drie.\nVier vijf.")]

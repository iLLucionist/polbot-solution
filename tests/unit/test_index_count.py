from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from polbot_corpus.discover import CorpusError
from polbot_corpus.indexing import read_chunks, wait_for_count


def counts(*values: int) -> Callable[[], int]:
    remaining: Iterator[int] = iter(values)
    return lambda: next(remaining)


def test_count_is_read_again_until_it_matches() -> None:
    sleeps: list[float] = []

    count = wait_for_count(counts(0, 120, 301), 301, sleep=sleeps.append)

    assert count == 301
    assert len(sleeps) == 2


def test_count_that_stays_different_fails_with_both_numbers() -> None:
    with pytest.raises(CorpusError) as raised:
        wait_for_count(lambda: 300, 301, sleep=lambda _: None)

    assert raised.value.problems == ["count: the index holds 300 documents, corpus.jsonl 301"]


def test_chunks_are_read_one_per_line(tmp_path: Path) -> None:
    line = (
        '{"id": "cao-1", "source_id": "cao", "title": "CAO", "section": null, "page": null,'
        ' "content": "a", "source_url": null, "source_file": "cao/cao.docx",'
        ' "access": ["all-employees"], "corpus_commit": "e781d50"}'
    )
    corpus_file = tmp_path / "corpus.jsonl"
    corpus_file.write_text(f"{line}\n{line.replace('cao-1', 'cao-2')}\n", encoding="utf-8")

    chunks = read_chunks(corpus_file)

    assert [chunk.id for chunk in chunks] == ["cao-1", "cao-2"]

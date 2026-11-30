import pytest

from polbot.retrieval.retriever import Hit
from polbot.retrieval.selection import select_hits
from polbot_contracts.chunk import Chunk
from polbot_eval.benchmark.coverage import (
    Miss,
    context_tokens,
    coverage,
    covered,
    mean_coverage,
    where_missed,
)


def make_hit(chunk_id: str, source_id: str) -> Hit:
    chunk = Chunk(
        id=chunk_id,
        source_id=source_id,
        title=source_id,
        section=None,
        page=None,
        content="tekst",
        source_url=None,
        source_file=f"{source_id}.docx",
        access=("all-employees",),
        corpus_commit="ee7b973c",
    )
    return Hit(chunk=chunk, score=1.0)


def selected_ids(hits: tuple[Hit, ...], top_k: int, per_source: int) -> set[str]:
    return {hit.chunk.id for hit in select_hits(hits, top_k, per_source)}


def test_key_point_is_covered_when_a_given_chunk_holds_a_place() -> None:
    assert covered((frozenset({"cao-1", "cao-2"}), frozenset({"cao-9"})), {"cao-2", "cao-3"}) == (
        True,
        False,
    )


def test_key_point_without_places_is_never_covered() -> None:
    assert covered((frozenset(),), {"cao-1"}) == (False,)


def test_coverage_is_the_share_of_covered_key_points() -> None:
    assert coverage((True, False, True, True)) == 0.75


def test_question_without_key_points_has_no_coverage() -> None:
    assert coverage(()) is None


def test_mean_leaves_out_questions_without_key_points() -> None:
    assert mean_coverage({"D1": 1.0, "D10": None, "D2": 0.5}) == 0.75


def test_mean_without_any_key_points_fails() -> None:
    with pytest.raises(ValueError):
        mean_coverage({"D10": None})


def test_missed_place_outside_the_hits_has_no_rank() -> None:
    hits = (make_hit("cao-1", "cao"),)

    assert where_missed(frozenset({"cao-9"}), hits, {"cao-1"}, 8) == Miss(
        rank=None, reason="not_in_hits"
    )


def test_place_after_a_full_list_was_cut_by_top_k() -> None:
    hits = (
        make_hit("cao-1", "cao"),
        make_hit("sabbatical-1", "sabbatical"),
        make_hit("cao-2", "cao"),
    )
    selected = selected_ids(hits, 2, 3)

    assert where_missed(frozenset({"cao-2"}), hits, selected, 2) == Miss(rank=3, reason="top_k")


def test_place_skipped_for_its_document_was_cut_by_the_source_limit() -> None:
    hits = (
        make_hit("cao-1", "cao"),
        make_hit("cao-2", "cao"),
        make_hit("sabbatical-1", "sabbatical"),
    )
    selected = selected_ids(hits, 8, 1)

    assert where_missed(frozenset({"cao-2"}), hits, selected, 8) == Miss(
        rank=2, reason="source_limit"
    )


def test_best_ranked_chunk_of_a_key_point_names_the_miss() -> None:
    hits = (make_hit("cao-1", "cao"), make_hit("cao-2", "cao"), make_hit("cao-3", "cao"))
    selected = selected_ids(hits, 1, 3)

    assert where_missed(frozenset({"cao-3", "cao-2"}), hits, selected, 1) == Miss(
        rank=2, reason="top_k"
    )


def test_context_tokens_count_the_block_of_fragments() -> None:
    hits = (make_hit("cao-1", "cao"), make_hit("cao-2", "cao"))

    assert context_tokens(hits, lambda text: text.count("[")) == 2
    assert context_tokens((), len) == len("<fragments>\n\n</fragments>")

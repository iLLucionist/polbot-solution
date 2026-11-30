import pytest

from polbot_eval.benchmark.judging import (
    KeyPointVerdict,
    Verdict,
    cited_a_place,
    cohen_kappa,
    named_flags,
    named_share,
    share_differing,
)

ANSWER = "De proeftijd is ten hoogste één maand [2]. Dat spreek je schriftelijk af [1][3]."
FRAGMENTS = ("cao-7", "cao-12", "cao-30")


def named(sentence: str) -> KeyPointVerdict:
    return KeyPointVerdict(number=1, named=True, sentence=sentence)


def test_cited_fragment_holding_a_place_counts() -> None:
    verdict = named("De proeftijd is ten hoogste één maand [2].")

    assert cited_a_place(verdict, ANSWER, FRAGMENTS, frozenset({"cao-12"})) is True


def test_cited_fragment_without_a_place_does_not_count() -> None:
    verdict = named("De proeftijd is ten hoogste één maand [2].")

    assert cited_a_place(verdict, ANSWER, FRAGMENTS, frozenset({"cao-7"})) is False


def test_sentence_the_judge_shortened_still_matches() -> None:
    verdict = named("ten hoogste één maand")

    assert cited_a_place(verdict, ANSWER, FRAGMENTS, frozenset({"cao-12"})) is True


def test_sentence_with_two_citations_counts_either() -> None:
    verdict = named("Dat spreek je schriftelijk af.")

    assert cited_a_place(verdict, ANSWER, FRAGMENTS, frozenset({"cao-30"})) is True


def test_number_outside_the_fragments_counts_for_nothing() -> None:
    verdict = named("Twee maanden mag niet [9].")

    assert (
        cited_a_place(verdict, "Twee maanden mag niet [9].", FRAGMENTS, frozenset({"cao-7"}))
        is False
    )


def test_no_matching_sentence_says_nothing_about_the_source() -> None:
    assert cited_a_place(named("Iets anders."), ANSWER, FRAGMENTS, frozenset({"cao-12"})) is None


def test_bold_text_in_the_answer_still_matches() -> None:
    answer = "De proeftijd is **ten hoogste één maand** [2]."

    assert (
        cited_a_place(
            named("De proeftijd is ten hoogste één maand."),
            answer,
            FRAGMENTS,
            frozenset({"cao-12"}),
        )
        is True
    )


def test_unnamed_key_point_has_no_citation_check() -> None:
    verdict = KeyPointVerdict(number=1, named=False, sentence="")

    assert cited_a_place(verdict, ANSWER, FRAGMENTS, frozenset({"cao-12"})) is None


def test_named_share_counts_the_named_key_points() -> None:
    verdict = Verdict(
        key_points=(named("a"), KeyPointVerdict(number=2, named=False, sentence="")),
        not_in_answer=(),
    )

    assert named_share(verdict, 2) == 0.5


def test_named_share_of_a_question_without_key_points_is_none() -> None:
    assert named_share(Verdict(key_points=(), not_in_answer=()), 0) is None


def test_verdicts_are_matched_to_key_points_by_number() -> None:
    verdict = Verdict(
        key_points=(
            KeyPointVerdict(number=2, named=True, sentence="b"),
            KeyPointVerdict(number=1, named=False, sentence=""),
        ),
        not_in_answer=(),
    )

    assert named_flags(verdict, 2) == (False, True)


def test_key_point_the_judge_skipped_is_not_named() -> None:
    verdict = Verdict(key_points=(named("a"),), not_in_answer=())

    assert named_flags(verdict, 3) == (True, False, False)
    assert named_share(verdict, 3) == pytest.approx(1 / 3)


def test_kappa_is_one_for_full_agreement() -> None:
    labels = [True, False, True, True]

    assert cohen_kappa(labels, labels) == 1.0


def test_kappa_is_zero_at_chance_agreement() -> None:
    assert cohen_kappa([True, True, False, False], [True, False, True, False]) == 0.0


def test_kappa_with_one_label_only_fails() -> None:
    with pytest.raises(ValueError):
        cohen_kappa([True, True], [True, True])


def test_share_differing_counts_the_differences() -> None:
    assert share_differing([True, False, True, False], [True, True, True, True]) == 0.5

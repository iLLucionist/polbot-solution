import pytest

from polbot_eval.benchmark.comparison import against_baseline, paired_permutation_p, result_of


def test_higher_score_is_a_win_lower_a_loss_and_the_same_a_tie() -> None:
    variant = {"D1": 1.0, "D2": 0.5, "D3": 0.5}
    baseline = {"D1": 0.5, "D2": 1.0, "D3": 0.5}

    assert against_baseline(variant, baseline) == {"D1": "win", "D2": "loss", "D3": "tie"}


def test_question_missing_in_the_baseline_is_left_out() -> None:
    assert against_baseline({"D1": 1.0, "X1": 1.0}, {"D1": 1.0}) == {"D1": "tie"}


def test_permutation_p_is_exact_when_every_pattern_fits() -> None:
    # Of the eight sign patterns of three equal differences, all plus and all minus are as extreme.
    assert paired_permutation_p([1.0, 1.0, 1.0], rounds=10_000, seed=7) == 0.25


def test_differences_of_zero_give_p_one() -> None:
    assert paired_permutation_p([0.0, 0.0, 0.0], rounds=10_000, seed=7) == 1.0


def test_random_patterns_give_the_same_p_with_the_same_seed() -> None:
    differences = [0.5, 0.25, -0.1, 0.3, 0.0, 0.2] * 4

    first = paired_permutation_p(differences, rounds=2_000, seed=7)
    second = paired_permutation_p(differences, rounds=2_000, seed=7)

    assert first == second
    assert 0 < first < 0.05


def test_random_patterns_count_the_observed_one() -> None:
    assert paired_permutation_p([1.0] * 30, rounds=100, seed=7) == pytest.approx(1 / 101)


def test_no_differences_fail() -> None:
    with pytest.raises(ValueError):
        paired_permutation_p([], rounds=100, seed=7)


def test_result_of_a_difference() -> None:
    assert (result_of(0.25), result_of(-0.25), result_of(0.0)) == ("win", "loss", "tie")

"""A variant against a baseline: win, loss or tie per question, and a paired permutation test.

Design §14.

Pure: the scores per question come in as arguments, and the random signs come from a
generator seeded by the caller.
"""

import random
from collections.abc import Mapping, Sequence
from itertools import product
from statistics import fmean
from typing import Literal

Result = Literal["win", "loss", "tie"]

# Two means that differ only by rounding count as equal, so the observed pattern counts itself.
_TOLERANCE = 1e-12


def against_baseline(
    variant: Mapping[str, float], baseline: Mapping[str, float]
) -> dict[str, Result]:
    """Return per question in both whether the variant scores higher, lower or the same."""
    results: dict[str, Result] = {}
    for question, score in variant.items():
        if question not in baseline:
            continue
        results[question] = result_of(score - baseline[question])
    return results


def result_of(difference: float) -> Result:
    """Return win for a positive difference, loss for a negative one, and tie for none."""
    if difference > 0:
        return "win"
    if difference < 0:
        return "loss"
    return "tie"


def paired_permutation_p(differences: Sequence[float], rounds: int, seed: int) -> float:
    """Return the two-sided p of the mean of paired differences, by flipping their signs.

    Under the null hypothesis each difference is as likely positive as negative. With at
    most `rounds` sign patterns all are counted exactly; otherwise `rounds` random ones,
    and the observed pattern counts as one of them, so p is never 0.

    Raises:
        ValueError: When there are no differences.
    """
    if not differences:
        raise ValueError("no differences")
    observed = abs(fmean(differences)) - _TOLERANCE

    # Every pattern when they fit, else random patterns from the seed.
    if 2 ** len(differences) <= rounds:
        patterns = list(product((1, -1), repeat=len(differences)))
        extreme = sum(1 for signs in patterns if _flipped_mean(differences, signs) >= observed)
        return extreme / len(patterns)
    generator = random.Random(seed)
    extreme = 1
    for _ in range(rounds):
        signs = [generator.choice((1, -1)) for _ in differences]
        if _flipped_mean(differences, signs) >= observed:
            extreme += 1
    return extreme / (rounds + 1)


def _flipped_mean(differences: Sequence[float], signs: Sequence[int]) -> float:
    """Return the absolute mean of the differences with their signs flipped by `signs`."""
    return abs(
        fmean(sign * difference for sign, difference in zip(signs, differences, strict=True))
    )

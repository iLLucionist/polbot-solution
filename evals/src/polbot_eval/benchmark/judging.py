"""The judgment of an answer against its key points, and the calibration of the judge (design §14).

The judge is a model call that returns a `Verdict`; code then checks whether the source
an answer cites for a key point is a place of it. Pure: answers, verdicts and labels come
in as arguments.
"""

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from polbot.services.citations import cited_numbers, sentences, without_citations
from polbot_eval.benchmark.places import folded


class KeyPointVerdict(BaseModel):
    """The judge on one key point: the sentence that names it, and whether the answer names it.

    `number` counts from 1 in the order of the key points; `sentence` is copied from the
    answer and is empty when the key point is not named. The sentence comes first, so the
    model writes its evidence before its verdict.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    number: int
    sentence: str
    named: bool


class NotInAnswerVerdict(BaseModel):
    """The judge on one line of `not_in_answer`: whether the answer says it anyway."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    number: int
    said: bool


class Verdict(BaseModel):
    """What the judge returns for one answer, in the fixed form of the call."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    key_points: tuple[KeyPointVerdict, ...]
    not_in_answer: tuple[NotInAnswerVerdict, ...]


def verdict_point(verdict: Verdict, number: int) -> KeyPointVerdict | None:
    """Return the judge's verdict on key point `number`, counted from 1; None when it gave none."""
    return next((point for point in verdict.key_points if point.number == number), None)


def named_flags(verdict: Verdict, count: int) -> tuple[bool, ...]:
    """Return per key point 1 to `count` whether the judge says the answer names it.

    The verdicts are matched by their number, not their place; a key point the judge
    skipped counts as not named.
    """
    flags: list[bool] = []
    for number in range(1, count + 1):
        point = verdict_point(verdict, number)
        flags.append(point is not None and point.named)
    return tuple(flags)


def named_share(verdict: Verdict, count: int) -> float | None:
    """Return the share of the question's `count` key points the answer names; None for none."""
    if count == 0:
        return None
    return sum(named_flags(verdict, count)) / count


def cited_a_place(
    verdict: KeyPointVerdict, answer: str, fragment_ids: Sequence[str], chunk_ids: frozenset[str]
) -> bool | None:
    """Return whether a fragment cited where the answer names the key point holds a place of it.

    The answer sentences that hold the judge's sentence, or lie inside it, give the cited
    numbers; a number outside the fragments counts for nothing. None when the key point is
    not named, or when no answer sentence matches the judge's sentence: that says nothing
    about the source, so the caller counts it apart.
    """
    if not verdict.named:
        return None

    # The cited numbers of every answer sentence that matches the judge's sentence.
    quote = _plain(verdict.sentence)
    matched = False
    numbers: set[int] = set()
    for sentence in sentences(answer):
        text = _plain(sentence)
        if quote and text and (quote in text or text in quote):
            matched = True
            numbers |= cited_numbers(sentence)
    if not matched:
        return None

    # A cited fragment that holds a place of the key point.
    cited = {fragment_ids[n - 1] for n in numbers if 1 <= n <= len(fragment_ids)}
    return bool(cited & chunk_ids)


def _plain(text: str) -> str:
    """Return a sentence folded, without citation numbers and without Markdown emphasis."""
    return folded(without_citations(text).replace("*", ""))


def cohen_kappa(first: Sequence[bool], second: Sequence[bool]) -> float:
    """Return Cohen's kappa of two raters' yes or no on the same items.

    Raises:
        ValueError: When the lists differ in length, are empty, or both raters give one
            and the same label to everything, where kappa is not defined.
    """
    if len(first) != len(second) or not first:
        raise ValueError("kappa needs two lists of the same, non-zero length")
    count = len(first)
    observed = sum(a == b for a, b in zip(first, second, strict=True)) / count

    # The agreement two raters with these shares of yes would reach by chance.
    yes_first, yes_second = sum(first) / count, sum(second) / count
    chance = yes_first * yes_second + (1 - yes_first) * (1 - yes_second)
    if chance == 1:
        raise ValueError("kappa is not defined when both raters give one label only")
    return (observed - chance) / (1 - chance)


def share_differing(first: Sequence[bool], second: Sequence[bool]) -> float:
    """Return the share of the items on which two runs of the judge differ.

    Raises:
        ValueError: When the lists differ in length or are empty.
    """
    if len(first) != len(second) or not first:
        raise ValueError("two lists of the same, non-zero length are needed")
    return sum(a != b for a, b in zip(first, second, strict=True)) / len(first)

"""The citation check after the stream: valid and invalid numbers and the coverage (design §5.4)."""

import re
from dataclasses import dataclass

from polbot_contracts.audit_event import CitationCounts

# A citation is [n], or several numbers in one pair of brackets: [1, 3]. The prompt asks
# for [1][3]; the second form is read too, so a slip in format does not make a grounded
# answer ungrounded.
_NUMBERS = r"\d+(?:\s*,\s*\d+)*"
_CITATION = re.compile(rf"\[({_NUMBERS})\]")

# A citation with the spaces before it, so "twee maanden [1]." becomes "twee maanden.".
_CITATION_AND_SPACES = re.compile(rf"[ \t]*{_CITATION.pattern}")

# A sentence runs to . ! or ? before whitespace or the end of the line, and takes along the
# citations right after it. "1.250" does not end a sentence; "art. 3" does.
_SENTENCE = re.compile(rf"\S.*?(?:[.!?]+(?:\s*\[{_NUMBERS}\])*(?=\s|$)|$)")


@dataclass(frozen=True)
class CitationCheck:
    """The citation numbers of an answer, split into valid and invalid, and the coverage.

    A number is valid when it points at a fragment the model was given. Both tuples are
    sorted and hold each number once.
    """

    valid: tuple[int, ...]
    invalid: tuple[int, ...]
    coverage: float

    @property
    def counts(self) -> CitationCounts:
        """Return the counts and the coverage as the audit event records them."""
        return CitationCounts(
            valid=len(self.valid), invalid=len(self.invalid), coverage=self.coverage
        )


def cited_numbers(text: str) -> frozenset[int]:
    """Return every number the text cites, as [n] or as [n, m]."""
    numbers: set[int] = set()
    for group in _CITATION.findall(text):
        numbers.update(int(number) for number in group.split(","))
    return frozenset(numbers)


def without_citations(text: str) -> str:
    """Return the text without its citation numbers, [n] and [n, m], and the spaces before them.

    A session keeps an earlier answer this way: its numbers belonged to the fragments of that
    turn, so none of them may reach a model again (design §5.5).
    """
    return _CITATION_AND_SPACES.sub("", text)


def sentences(answer: str) -> tuple[str, ...]:
    """Return the sentences of the answer; every line holds at least one.

    An abbreviation such as "art. 3" splits a sentence: in M0 the coverage is a measure,
    not a condition for `answered` (design §5.4).
    """
    found: list[str] = []
    for line in answer.splitlines():
        found.extend(_SENTENCE.findall(line))
    return tuple(found)


def is_valid(number: int, offered: int) -> bool:
    """Return whether a cited number points at one of the fragments numbered 1 to `offered`."""
    return 1 <= number <= offered


def coverage(answer: str, offered: int) -> float:
    """Return the share of the sentences that carry a valid citation; 0 for an empty answer."""
    found = sentences(answer)
    if not found:
        return 0.0
    cited = [s for s in found if any(is_valid(n, offered) for n in cited_numbers(s))]
    return len(cited) / len(found)


def check_citations(answer: str, offered: int) -> CitationCheck:
    """Check the citations of an answer against the fragments numbered 1 to `offered`."""
    cited = cited_numbers(answer)
    valid = frozenset(n for n in cited if is_valid(n, offered))
    return CitationCheck(
        valid=tuple(sorted(valid)),
        invalid=tuple(sorted(cited - valid)),
        coverage=coverage(answer, offered),
    )

"""The sentinel check on the buffered first tokens of an answer (design §5.4 point 3)."""

from typing import Literal

# The fixed start of an answer the fragments give no ground for; the prompt file names it.
SENTINEL = "[[ONVOLDOENDE]]"

SentinelCheck = Literal["sentinel", "answer", "undecided"]


def check_sentinel(buffered: str) -> SentinelCheck:
    """Return whether the buffered start of an answer is the sentinel, an answer, or not yet clear.

    Leading whitespace is ignored. `undecided` means the text so far, an empty one included,
    can still become the sentinel: buffer more tokens. A stream that ends undecided gave an
    answer, which then has no valid citation.
    """
    text = buffered.lstrip()
    if text.startswith(SENTINEL):
        return "sentinel"
    if SENTINEL.startswith(text):
        return "undecided"
    return "answer"

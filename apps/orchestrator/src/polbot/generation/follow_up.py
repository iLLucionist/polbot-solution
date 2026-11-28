"""The block of follow-up questions at the end of a model answer (design §5.4 point 7)."""

import re

# The line that starts the block; the prompt file names it, as it names the sentinel.
FOLLOW_UP_MARKER = "[[VERVOLGVRAGEN]]"

# A list mark or a number in front of a question: "- ", "* ", "• ", "1. " or "1) ".
_LIST_MARK = re.compile(r"^(?:[-*•]|\d+[.)])\s+")


def answer_text(model_text: str) -> str:
    """Return the answer without the block: the text before the first marker.

    Trailing whitespace is removed. Without a marker it is the whole text.
    """
    return model_text.partition(FOLLOW_UP_MARKER)[0].rstrip()


def visible_text(model_text: str) -> str:
    """Return the part of the model text so far that may go to the channel.

    Without a marker, the end is held back while it can still become the marker, and so
    is trailing whitespace. As the model text grows, each result starts with the one
    before it: `ChatService` sends only what was added.
    """
    if FOLLOW_UP_MARKER in model_text:
        return answer_text(model_text)
    text = model_text.rstrip()
    return text.removesuffix(_marker_start_at_end(text)).rstrip()


def _marker_start_at_end(text: str) -> str:
    """Return the longest end of `text` that is the start of the marker; empty when none is."""
    for length in range(len(FOLLOW_UP_MARKER) - 1, 0, -1):
        if text.endswith(FOLLOW_UP_MARKER[:length]):
            return FOLLOW_UP_MARKER[:length]
    return ""


def follow_up_questions(model_text: str, limit: int, max_chars: int) -> tuple[str, ...]:
    """Return the questions in the block after the first marker, one per line, at most `limit`.

    The questions keep the order the model gave them. Without a marker there are none.

    Args:
        model_text: All text the model produced.
        limit: The most questions to return; 0 returns none.
        max_chars: The most characters of one question, after its list mark is removed.
    """
    # No marker, no block.
    _, marker, block = model_text.partition(FOLLOW_UP_MARKER)
    if not marker:
        return ()

    # One question per line without its list mark; empty, too long and repeated lines go.
    questions: list[str] = []
    for line in block.splitlines():
        question = _LIST_MARK.sub("", line.strip())
        if question and len(question) <= max_chars and question not in questions:
            questions.append(question)
    return tuple(questions[:limit])

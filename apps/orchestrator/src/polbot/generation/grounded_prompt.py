"""The grounded prompt: the hits as numbered fragments, then the question (design §5.4)."""

import hashlib

from polbot.generation.generator import Prompt
from polbot.generation.markers import remove_markers
from polbot.retrieval.retriever import Hit

# The tags that delimit the fragments and the question in the message. They are removed
# from every text put between them, so a fragment or a question cannot close its block
# and pose as another fragment or as the instructions.
_MARKERS = ("fragments", "question")


def format_fragment(number: int, hit: Hit) -> str:
    """Return a hit as fragment `[number]`: a header with title, section and page, then its text.

    A section or page the chunk lacks is left out of the header.
    """
    chunk = hit.chunk
    page = f"p. {chunk.page}" if chunk.page is not None else None
    header = " · ".join(part for part in (chunk.title, chunk.section, page) if part)
    return remove_markers(f"[{number}] {header}\n{chunk.content}", _MARKERS)


def build_prompt(instructions: str, question: str, hits: tuple[Hit, ...]) -> Prompt:
    """Return the prompt: the instructions, and a message with the fragments, then the question.

    The hits are numbered from 1 in the order given; the citation check counts the same way.
    """
    fragments = "\n\n".join(format_fragment(n, hit) for n, hit in enumerate(hits, start=1))
    message = (
        f"<fragments>\n{fragments}\n</fragments>\n\n"
        f"<question>\n{remove_markers(question, _MARKERS)}\n</question>"
    )
    return Prompt(instructions=instructions, message=message)


def prompt_version(instructions: str) -> str:
    """Return the version of the prompt instructions: the first 12 hex digits of their SHA-256.

    It changes with every edit of the prompt file and stays the same across commits that leave
    the file alone. The format of the message is code: the image tag versions that.
    """
    return hashlib.sha256(instructions.encode("utf-8")).hexdigest()[:12]

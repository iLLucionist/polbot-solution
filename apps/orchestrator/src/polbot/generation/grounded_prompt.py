"""The grounded prompt: the hits as numbered fragments, the conversation if any, the question.

Design §5.4 points 1 and 2.
"""

import hashlib

from polbot.conversation.session import Turn
from polbot.generation.generator import Prompt
from polbot.generation.markers import remove_markers
from polbot.generation.rewrite_prompt import format_turn
from polbot.retrieval.retriever import Hit

# The tags that delimit the fragments, the conversation and the question in the message.
# They are removed from every text put between them, so a fragment, an earlier turn or a
# question cannot close its block and pose as another block or as the instructions. Both
# prompts remove all three, so the tag of the conversation goes without a session too.
_MARKERS = ("fragments", "conversation", "question")


def format_fragment(number: int, hit: Hit) -> str:
    """Return a hit as fragment `[number]`: a header with title, section and page, then its text.

    A section or page the chunk lacks is left out of the header.
    """
    chunk = hit.chunk
    page = f"p. {chunk.page}" if chunk.page is not None else None
    header = " · ".join(part for part in (chunk.title, chunk.section, page) if part)
    return remove_markers(f"[{number}] {header}\n{chunk.content}", _MARKERS)


def fragments_block(hits: tuple[Hit, ...]) -> str:
    """Return the block of fragments: the hits numbered from 1 in the order given.

    The citation check counts the same way.
    """
    fragments = "\n\n".join(format_fragment(n, hit) for n, hit in enumerate(hits, start=1))
    return f"<fragments>\n{fragments}\n</fragments>"


def conversation_block(turns: tuple[Turn, ...]) -> str:
    """Return the block of the conversation: the earlier turns oldest first, a blank line apart.

    Each turn is labelled as in the rewrite prompt; a turn without a kept answer shows only
    its question.
    """
    formatted = "\n\n".join(remove_markers(format_turn(turn), _MARKERS) for turn in turns)
    return f"<conversation>\n{formatted}\n</conversation>"


def question_block(question: str) -> str:
    """Return the block of the question."""
    return f"<question>\n{remove_markers(question, _MARKERS)}\n</question>"


def build_prompt(instructions: str, question: str, hits: tuple[Hit, ...]) -> Prompt:
    """Return the prompt of a single question: the instructions, the fragments, the question."""
    message = f"{fragments_block(hits)}\n\n{question_block(question)}"
    return Prompt(instructions=instructions, message=message)


def build_conversation_prompt(
    instructions: str,
    conversation_instructions: str,
    turns: tuple[Turn, ...],
    question: str,
    hits: tuple[Hit, ...],
) -> Prompt:
    """Return the prompt of a question inside a conversation.

    The instructions are followed by the rules for a conversation, a blank line apart; the
    message holds the fragments, the earlier turns and the question, in that order.
    """
    rules = f"{instructions.rstrip()}\n\n{conversation_instructions}"
    blocks = (fragments_block(hits), conversation_block(turns), question_block(question))
    return Prompt(instructions=rules, message="\n\n".join(blocks))


def prompt_version(instructions: str) -> str:
    """Return the version of the prompt instructions: the first 12 hex digits of their SHA-256.

    It changes with every edit of the prompt file and stays the same across commits that leave
    the file alone. The format of the message is code: the image tag versions that.
    """
    return hashlib.sha256(instructions.encode("utf-8")).hexdigest()[:12]

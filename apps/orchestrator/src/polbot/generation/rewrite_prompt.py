"""The rewrite prompt: the earlier turns of a session, then the new question (design §5.5).

The format matches what `prompts/rewrite-question.md` tells the model.
"""

from polbot.conversation.session import Turn
from polbot.generation.generator import Prompt
from polbot.generation.markers import remove_markers

# The tags that delimit the turns and the new question in the message. They are removed
# from every text put between them, so a turn or the question cannot close its block.
_MARKERS = ("turns", "question")


def format_turn(turn: Turn) -> str:
    """Return a turn as text: its question and, when there is one, its answer, each labelled.

    The labels are Dutch, the language of the instructions that name them.
    """
    lines = [f"Vraag: {turn.question}"]
    if turn.answer is not None:
        lines.append(f"Antwoord: {turn.answer}")
    return remove_markers("\n".join(lines), _MARKERS)


def build_rewrite_prompt(instructions: str, turns: tuple[Turn, ...], question: str) -> Prompt:
    """Return the prompt: the instructions, and a message with the turns, then the new question.

    The turns are given oldest first and keep that order, separated by a blank line.
    """
    formatted = "\n\n".join(format_turn(turn) for turn in turns)
    message = (
        f"<turns>\n{formatted}\n</turns>\n\n"
        f"<question>\n{remove_markers(question, _MARKERS)}\n</question>"
    )
    return Prompt(instructions=instructions, message=message)

"""The rewrite call: a follow-up question rewritten into a standalone question (design §5.5).

It reads the stream of the same `Generator` port as the answer, on its own deployment, so
`store=False`, the output limit and the platform signals of design §5.3 stay in one place.
The model answers in JSON (Structured Outputs): first whether the new question refers to the
conversation, then its subject and the facts the employee gave, and only then the question.
Fields written before the answer work as a short reasoning step for a small model.
"""

import re
from contextlib import aclosing
from dataclasses import dataclass, replace
from typing import Any

from openai.types.responses import ResponseFormatTextJSONSchemaConfigParam
from pydantic import BaseModel, ConfigDict, ValidationError

from polbot.conversation.session import same_question
from polbot.generation.generator import GenerationEnd, GenerationError, Generator, Prompt

# The JSON schema of the answer, strict: every field required, nothing else allowed. The
# model writes the fields in this order, so the question comes last.
REWRITE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "refers_to_conversation": {"type": "boolean"},
        "subject": {"type": "string"},
        "user_facts": {"type": "array", "items": {"type": "string"}},
        "standalone_question": {"type": "string"},
    },
    "required": ["refers_to_conversation", "subject", "user_facts", "standalone_question"],
    "additionalProperties": False,
}
REWRITE_FORMAT: ResponseFormatTextJSONSchemaConfigParam = {
    "type": "json_schema",
    "name": "rewrite",
    "strict": True,
    "schema": REWRITE_SCHEMA,
}


class RewriteOutput(BaseModel):
    """What the model wrote, field by field, in the order of `REWRITE_FORMAT`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    refers_to_conversation: bool
    subject: str
    user_facts: tuple[str, ...]
    standalone_question: str


class RewriteFormatError(GenerationError):
    """The rewrite call completed, but its text is not the JSON of `REWRITE_FORMAT`."""


class RewriteUnusableError(GenerationError):
    """The rewrite step gave no question to go on with: none, or one too long (design §5.5)."""


@dataclass(frozen=True)
class Rewrite:
    """What the rewrite step gave: the question to use, what the model wrote, and each end.

    `question` is empty and `output` None when the last call did not complete;
    `check_rewritten_question` decides whether the question is usable. `ends` holds the end
    of every call in order: two when the first call needed a second try (`needs_second_try`).
    """

    question: str
    output: RewriteOutput | None
    ends: tuple[GenerationEnd, ...]

    @property
    def end(self) -> GenerationEnd:
        """Return the end of the last call: it decides how the step ended."""
        return self.ends[-1]

    @property
    def attempts(self) -> int:
        """Return the number of calls the step made."""
        return len(self.ends)


def parse_rewrite_output(text: str) -> RewriteOutput:
    """Return the fields of the model's JSON.

    Raises:
        RewriteFormatError: When the text is no JSON or does not match the format.
    """
    try:
        return RewriteOutput.model_validate_json(text)
    except ValidationError as error:
        raise RewriteFormatError("the rewrite call returned no valid JSON") from error


def compact(text: str) -> str:
    """Return the text in lower case without spaces or punctuation: "ziek melden" → "ziekmelden"."""
    return re.sub(r"\W+", "", text.casefold())


def subject_words(subject: str) -> list[str]:
    """Return the words of four or more letters of the subject the model named, in lower case."""
    return [word for word in re.findall(r"\w+", subject.casefold()) if len(word) >= 4]


def added_subject_words(question: str, subject: str) -> list[str]:
    """Return the subject words that the question as asked lacks.

    A word counts as present by its first six letters in the text without spaces, so
    "sabbatical" covers "sabbaticalverlof" and "ziek melden" covers "ziekmelding".
    """
    asked = compact(question)
    return [word for word in subject_words(subject) if word[:6] not in asked]


def names_its_subject(question: str, output: RewriteOutput) -> bool:
    """Return whether the question as asked already holds every word of the subject the model named.

    A subject without a word of four or more letters has nothing to check: False, and what
    the model said holds. This simple rule was derived from the recorded outputs of the
    measurement of 28 and 29 November 2026 (design §5.5); it can let a real follow-up go
    on as asked when that question already holds the word of its subject.
    """
    return bool(subject_words(output.subject)) and not added_subject_words(question, output.subject)


def chosen_question(question: str, output: RewriteOutput) -> str:
    """Return the question to search with: the original when it needs no conversation.

    A question goes on exactly as asked when the model says it stands on its own, or when
    it names its own subject (design §5.5), whatever the model wrote in
    `standalone_question`: code decides that, so the model cannot change a word of it.
    """
    if not output.refers_to_conversation or names_its_subject(question, output):
        return question
    return output.standalone_question.strip()


def is_copied(question: str, output: RewriteOutput) -> bool:
    """Return whether the model says the question refers to the conversation, yet copied it.

    Case and whitespace do not count: a copy with another capital is still a copy.
    """
    return output.refers_to_conversation and same_question(output.standalone_question, question)


def misses_subject(question: str, output: RewriteOutput) -> bool:
    """Return whether the rewrite of a question that refers back leaves out the subject it adds.

    The model names the subject itself. Its words that the question as asked lacks are what
    the rewrite must add; when none of them is in the rewritten question ("Mag dat bij een
    vast contract?" for "proeftijd"), it is not standalone yet. When the subject adds no
    such word, it cannot be checked.
    """
    added = added_subject_words(question, output.subject)
    rewritten = compact(output.standalone_question)
    present = any(word[:6] in rewritten for word in added)
    return output.refers_to_conversation and bool(added) and not present


def needs_second_try(question: str, output: RewriteOutput) -> bool:
    """Return whether the rewrite of a question that refers back is a copy or misses its subject.

    A question that names its own subject goes on as asked, so it never needs one.
    """
    if names_its_subject(question, output):
        return False
    return is_copied(question, output) or misses_subject(question, output)


async def read_text(generator: Generator, prompt: Prompt) -> tuple[str, GenerationEnd]:
    """Read the stream of `generator` to its end and return the joined text with its end.

    Raises:
        GenerationError: When the call fails, or the stream stops without its end event.
    """
    # Close the stream whatever ends the reading, so the model call never stays open.
    pieces: list[str] = []
    end: GenerationEnd | None = None
    async with aclosing(generator.stream(prompt)) as events:
        async for event in events:
            if isinstance(event, GenerationEnd):
                end = event
            else:
                pieces.append(event.text)

    # The port promises one end event; without it the call cannot be judged.
    if end is None:
        raise GenerationError("the rewrite stream stopped without an end event")
    return "".join(pieces), end


async def rewrite_once(generator: Generator, prompt: Prompt, question: str) -> Rewrite:
    """Make one rewrite call for `question` and return the question to use with the output.

    Raises:
        GenerationError: When the call fails or the stream stops without its end event.
        RewriteFormatError: When a completed call returned no valid JSON.
    """
    # A call that did not complete (filter, output limit) has no usable JSON.
    text, end = await read_text(generator, prompt)
    if end.status != "completed":
        return Rewrite(question="", output=None, ends=(end,))

    output = parse_rewrite_output(text)
    return Rewrite(question=chosen_question(question, output), output=output, ends=(end,))


async def rewrite_question(generator: Generator, prompt: Prompt, question: str) -> Rewrite:
    """Make the rewrite call, and once more when the first answer needs a second try.

    `generator` must ask for `REWRITE_FORMAT`; `prompt` holds the turns and `question`. The
    second answer is used as it is, also when it copies again; the result keeps the end of
    both calls. Whether the question is usable is decided by `check_rewritten_question`.

    Raises:
        GenerationError: When a call fails or a stream stops without its end event.
        RewriteFormatError: When a completed call returned no valid JSON.
    """
    first = await rewrite_once(generator, prompt, question)
    if first.output is None or not needs_second_try(question, first.output):
        return first
    second = await rewrite_once(generator, prompt, question)
    return replace(second, ends=(*first.ends, *second.ends))


def check_rewritten_question(rewrite: Rewrite, max_question_chars: int) -> None:
    """Raise `RewriteUnusableError` when the question is empty or longer than `max_question_chars`.

    Empty is also the question of a call that did not complete; the caller has handled the
    content filter before (design §5.5).
    """
    if not rewrite.question:
        raise RewriteUnusableError("the rewrite step gave no question")
    if len(rewrite.question) > max_question_chars:
        raise RewriteUnusableError("the rewritten question is longer than maxQuestionChars")

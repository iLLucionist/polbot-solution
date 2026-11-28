"""Generation port: the streamed call to the chat model (design §5.2 steps 8 and 9, §5.3)."""

from collections.abc import AsyncGenerator
from dataclasses import dataclass
from typing import Literal, Protocol

from polbot_contracts.audit_event import TokenCounts

# How a model call ended, as the adapter reads it from the platform signals of
# design §5.3. A filtered question ends before any text; a filtered answer after some.
EndStatus = Literal["completed", "output_limit", "content_filter_input", "content_filter_output"]


@dataclass(frozen=True)
class Prompt:
    """What the model gets: the fixed instructions and the message with numbered fragments."""

    instructions: str
    message: str


@dataclass(frozen=True)
class TextDelta:
    """A piece of answer text, in the order the model produced it."""

    text: str


@dataclass(frozen=True)
class GenerationEnd:
    """The last event of a model call: how it ended and what it cost."""

    status: EndStatus
    content_filter_category: str | None
    tokens: TokenCounts | None


GenerationEvent = TextDelta | GenerationEnd


class GenerationError(Exception):
    """The model call failed for a reason that is no platform signal of design §5.3."""


class Generator(Protocol):
    """Streams the answer of the chat model to a prompt."""

    def stream(self, prompt: Prompt) -> AsyncGenerator[GenerationEvent]:
        """Yield text deltas and then exactly one `GenerationEnd`.

        The reader closes the stream when it stops reading, also halfway; an adapter
        releases its connection to the model then.

        Raises:
            GenerationError: When the call fails before or during the stream.
        """
        ...

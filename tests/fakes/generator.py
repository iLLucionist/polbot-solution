"""Fakes of the `Generator` port: fixed events that fail or hang, or one text per call."""

import asyncio
from collections.abc import AsyncGenerator

from polbot.generation.generator import (
    GenerationEnd,
    GenerationError,
    GenerationEvent,
    Prompt,
    TextDelta,
)


class FakeGenerator:
    """Yields the events it was given and records every prompt.

    With `fails_after` set, it raises `GenerationError` after that many events. With
    `hangs_after` set, it yields that many events and then never goes on. `closed` says
    whether the last stream has ended or was closed by its reader.
    """

    def __init__(
        self,
        events: tuple[GenerationEvent, ...],
        fails_after: int | None = None,
        hangs_after: int | None = None,
    ) -> None:
        """Keep the events to yield and when to fail or hang."""
        self.events = events
        self.fails_after = fails_after
        self.hangs_after = hangs_after
        self.prompts: list[Prompt] = []
        self.closed = False

    async def stream(self, prompt: Prompt) -> AsyncGenerator[GenerationEvent]:
        """Record the prompt, then yield the events, failing or hanging where asked."""
        self.prompts.append(prompt)
        stop = self.hangs_after if self.fails_after is None else self.fails_after
        try:
            for event in self.events[:stop]:
                yield event
            if self.hangs_after is not None:
                await asyncio.Event().wait()
            if self.fails_after is not None:
                raise GenerationError("fake model call failed")
        finally:
            self.closed = True


class ScriptedGenerator:
    """Answers each call with the next text of its script, then ends with `end`."""

    def __init__(self, texts: tuple[str, ...], end: GenerationEnd) -> None:
        """Keep the texts, one per call, and the end event of every call."""
        self.texts = texts
        self.end = end
        self.calls = 0

    async def stream(self, prompt: Prompt) -> AsyncGenerator[GenerationEvent]:
        """Yield the next text of the script as one delta, then the end event."""
        text = self.texts[self.calls]
        self.calls += 1
        yield TextDelta(text)
        yield self.end

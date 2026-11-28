"""Fake of the `Generator` port: streams fixed events, fails or hangs."""

import asyncio
from collections.abc import AsyncGenerator

from polbot.generation.generator import GenerationError, GenerationEvent, Prompt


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

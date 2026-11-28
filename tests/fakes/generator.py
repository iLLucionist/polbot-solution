"""Fake of the `Generator` port: streams fixed events or fails."""

from collections.abc import AsyncIterator

from polbot.generation.generator import GenerationError, GenerationEvent, Prompt


class FakeGenerator:
    """Yields the events it was given and records every prompt.

    With `fails_after` set, it raises `GenerationError` after that many events.
    """

    def __init__(self, events: tuple[GenerationEvent, ...], fails_after: int | None = None) -> None:
        """Keep the events to yield and when to fail."""
        self.events = events
        self.fails_after = fails_after
        self.prompts: list[Prompt] = []

    async def stream(self, prompt: Prompt) -> AsyncIterator[GenerationEvent]:
        """Record the prompt, then yield the events, failing where asked."""
        self.prompts.append(prompt)
        for event in self.events[: self.fails_after]:
            yield event
        if self.fails_after is not None:
            raise GenerationError("fake model call failed")

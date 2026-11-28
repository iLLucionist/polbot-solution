"""Fake of `EmbedQuestion`: returns a fixed vector or fails, and records every question."""

import httpx2
from openai import APIConnectionError


class FakeEmbedder:
    """Returns the vector it was given, or raises `APIConnectionError` as the SDK does offline."""

    def __init__(self, vector: list[float] | None = None, fails: bool = False) -> None:
        """Keep the vector to return, or whether to fail."""
        self.vector = vector if vector is not None else [0.1, 0.2, 0.3]
        self.fails = fails
        self.questions: list[str] = []

    async def __call__(self, question: str) -> list[float]:
        """Record the question, then return the vector or fail."""
        self.questions.append(question)
        if self.fails:
            raise APIConnectionError(request=httpx2.Request("POST", "https://fake.invalid"))
        return self.vector

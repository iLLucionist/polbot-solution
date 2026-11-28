"""Shared helpers for the model adapter tests: SDK-typed stream events served without network.

A real `AsyncOpenAI` client talks to an `httpx2.MockTransport`, so the adapter parses
the bytes the way it parses the API, and every request it sends is recorded.
"""

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx2
from openai import AsyncOpenAI
from openai.types.responses import (
    Response,
    ResponseCompletedEvent,
    ResponseFormatTextConfigParam,
    ResponseIncompleteEvent,
    ResponseTextDeltaEvent,
)
from openai.types.shared import ReasoningEffort
from pydantic import BaseModel

from polbot.generation.generator import GenerationEvent, Prompt
from polbot.generation.model_adapter import ResponsesGenerator

MAX_OUTPUT_TOKENS = 2000
PROMPT = Prompt(instructions="Antwoord alleen uit de fragmenten.", message="<question>Proeftijd?")
USAGE = {
    "input_tokens": 3000,
    "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
    "output_tokens": 400,
    "output_tokens_details": {"reasoning_tokens": 150},
    "total_tokens": 3400,
}

Handler = Callable[[httpx2.Request], httpx2.Response]


def response(status: str, reason: str | None = None, **extra: Any) -> Response:
    """Return a response of the Responses API with the given status and incomplete reason."""
    return Response.model_validate(
        {
            "id": "resp_1",
            "created_at": 0,
            "model": "chat-made-up",
            "object": "response",
            "output": [],
            "parallel_tool_calls": False,
            "tool_choice": "auto",
            "tools": [],
            "status": status,
            "incomplete_details": {"reason": reason} if reason else None,
            "usage": USAGE,
            **extra,
        }
    )


def delta(text: str, number: int = 1) -> ResponseTextDeltaEvent:
    """Return the stream event of one piece of answer text."""
    return ResponseTextDeltaEvent(
        type="response.output_text.delta",
        delta=text,
        item_id="msg_1",
        output_index=0,
        content_index=0,
        logprobs=[],
        sequence_number=number,
    )


def completed() -> ResponseCompletedEvent:
    """Return the stream event of a completed answer."""
    return ResponseCompletedEvent(
        type="response.completed", response=response("completed"), sequence_number=99
    )


def incomplete(reason: str, **extra: Any) -> ResponseIncompleteEvent:
    """Return the stream event of an answer that stopped early for `reason`."""
    return ResponseIncompleteEvent(
        type="response.incomplete",
        response=response("incomplete", reason, **extra),
        sequence_number=99,
    )


def sse(*events: BaseModel) -> bytes:
    """Return the events as the server-sent events the API streams."""
    lines = [
        f"event: {event.model_dump()['type']}\ndata: {event.model_dump_json()}\n\n"
        for event in events
    ]
    return "".join(lines).encode()


def streaming(requests: list[dict[str, Any]], *events: BaseModel) -> Handler:
    """Return a handler that records each request body and streams the events."""

    def answer(request: httpx2.Request) -> httpx2.Response:
        requests.append(json.loads(request.content))
        return httpx2.Response(
            200, headers={"content-type": "text/event-stream"}, content=sse(*events)
        )

    return answer


def refusing(status: int, body: dict[str, Any]) -> Handler:
    """Return a handler that refuses every request with `status` and the JSON `body`."""
    return lambda request: httpx2.Response(status, json=body)


def generator(
    handler: Handler,
    reasoning_effort: ReasoningEffort = "low",
    text_format: ResponseFormatTextConfigParam | None = None,
) -> ResponsesGenerator:
    """Return the adapter on a real client whose requests go to `handler`."""
    client = AsyncOpenAI(
        base_url="https://aif-made-up.openai.azure.com/openai/v1/",
        api_key="made-up",
        max_retries=0,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )
    return ResponsesGenerator(
        client, "chat-made-up", MAX_OUTPUT_TOKENS, reasoning_effort, text_format
    )


def read_all(adapter: ResponsesGenerator) -> list[GenerationEvent]:
    """Return every event the adapter yields for the prompt."""

    async def read() -> list[GenerationEvent]:
        return [event async for event in adapter.stream(PROMPT)]

    return asyncio.run(read())


class EndlessStream(httpx2.AsyncByteStream):
    """A response body that sends its first chunk and then waits; records whether it was closed."""

    def __init__(self, first: bytes) -> None:
        self.first = first
        self.closed = False

    async def __aiter__(self) -> AsyncIterator[bytes]:
        yield self.first
        await asyncio.Event().wait()

    async def aclose(self) -> None:
        self.closed = True

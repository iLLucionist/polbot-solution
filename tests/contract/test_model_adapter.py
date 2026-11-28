import asyncio
from typing import Any

import httpx2
from tests.model_stream import (
    MAX_OUTPUT_TOKENS,
    PROMPT,
    EndlessStream,
    completed,
    delta,
    generator,
    incomplete,
    read_all,
    refusing,
    sse,
    streaming,
)

from polbot.generation.generator import GenerationEnd, TextDelta

FILTERED_VIOLENCE = [
    {
        "blocked": True,
        "source_type": "completion",
        "content_filter_results": {
            "hate": {"filtered": False, "severity": "safe"},
            "violence": {"filtered": True, "severity": "medium"},
        },
    }
]


def test_model_call_sets_output_token_limit() -> None:
    requests: list[dict[str, Any]] = []
    adapter = generator(streaming(requests, delta("Twee maanden [1]."), completed()))

    read_all(adapter)

    assert [request["max_output_tokens"] for request in requests] == [MAX_OUTPUT_TOKENS]


def test_model_call_stores_nothing_at_the_platform() -> None:
    requests: list[dict[str, Any]] = []
    adapter = generator(streaming(requests, delta("Twee maanden [1]."), completed()))

    read_all(adapter)

    assert [request["store"] for request in requests] == [False]


def test_hit_output_limit_gives_output_limit() -> None:
    adapter = generator(streaming([], delta("De proeftijd"), incomplete("max_output_tokens")))

    events = read_all(adapter)

    assert events[0] == TextDelta("De proeftijd")
    assert isinstance(events[-1], GenerationEnd)
    assert events[-1].status == "output_limit"


def test_filtered_answer_gives_content_filter_output_with_category() -> None:
    end_event = incomplete("content_filter", content_filters=FILTERED_VIOLENCE)
    adapter = generator(streaming([], delta("Bij agressie"), end_event))

    events = read_all(adapter)

    assert isinstance(events[-1], GenerationEnd)
    assert events[-1].status == "content_filter_output"
    assert events[-1].content_filter_category == "violence"


def test_filtered_question_gives_content_filter_input() -> None:
    body = {
        "error": {
            "code": "content_filter",
            "message": "The response was filtered",
            "param": "prompt",
            "status": 400,
            "content_filters": [{**FILTERED_VIOLENCE[0], "source_type": "prompt"}],
        }
    }
    adapter = generator(refusing(400, body))

    events = read_all(adapter)

    assert events == [
        GenerationEnd(
            status="content_filter_input", content_filter_category="violence", tokens=None
        )
    ]


def test_closing_the_stream_halfway_closes_the_model_response() -> None:
    body = EndlessStream(sse(delta("De proeftijd")))
    adapter = generator(
        lambda request: httpx2.Response(
            200, headers={"content-type": "text/event-stream"}, stream=body
        )
    )

    # Look right after the close: at its end asyncio.run closes every open generator anyway.
    async def closed_after_closing_halfway() -> bool:
        events = adapter.stream(PROMPT)
        await anext(events)
        await events.aclose()
        return body.closed

    assert asyncio.run(closed_after_closing_halfway())

from typing import Any

import pytest
from openai.types.responses import ResponseFailedEvent
from tests.model_stream import (
    PROMPT,
    completed,
    delta,
    generator,
    read_all,
    refusing,
    response,
    streaming,
)

from polbot.generation.generator import GenerationEnd, GenerationError, TextDelta
from polbot_contracts.audit_event import TokenCounts


def failed() -> ResponseFailedEvent:
    error = {"code": "server_error", "message": "Something went wrong."}
    return ResponseFailedEvent(
        type="response.failed", response=response("failed", error=error), sequence_number=99
    )


def test_completed_answer_gives_the_deltas_then_one_end_with_tokens() -> None:
    adapter = generator(
        streaming([], delta("De proeftijd "), delta("duurt twee maanden [1]."), completed())
    )

    events = read_all(adapter)

    assert events == [
        TextDelta("De proeftijd "),
        TextDelta("duurt twee maanden [1]."),
        GenerationEnd(
            status="completed",
            content_filter_category=None,
            tokens=TokenCounts(input_tokens=3000, output_tokens=400, reasoning_tokens=150),
        ),
    ]


def test_request_asks_the_deployment_with_the_prompt_and_stores_nothing() -> None:
    requests: list[dict[str, Any]] = []
    adapter = generator(streaming(requests, completed()))

    read_all(adapter)

    [request] = requests
    assert request["model"] == "chat-made-up"
    assert request["instructions"] == PROMPT.instructions
    assert request["input"] == PROMPT.message
    assert request["stream"] is True
    assert request["store"] is False


def test_reasoning_effort_is_sent_when_configured() -> None:
    requests: list[dict[str, Any]] = []
    adapter = generator(streaming(requests, completed()), reasoning_effort="low")

    read_all(adapter)

    assert requests[0]["reasoning"] == {"effort": "low"}


def test_reasoning_effort_is_left_out_when_not_configured() -> None:
    requests: list[dict[str, Any]] = []
    adapter = generator(streaming(requests, completed()), reasoning_effort=None)

    read_all(adapter)

    assert "reasoning" not in requests[0]


def test_failed_response_raises_generation_error() -> None:
    adapter = generator(streaming([], delta("De proeftijd"), failed()))

    with pytest.raises(GenerationError):
        read_all(adapter)


def test_refusal_for_another_reason_raises_generation_error() -> None:
    body = {"error": {"code": "invalid_request", "message": "Bad request."}}
    adapter = generator(refusing(400, body))

    with pytest.raises(GenerationError):
        read_all(adapter)


def test_refused_token_raises_generation_error() -> None:
    body = {"error": {"code": "PermissionDenied", "message": "No access."}}
    adapter = generator(refusing(401, body))

    with pytest.raises(GenerationError):
        read_all(adapter)


def test_generation_error_does_not_show_the_question() -> None:
    adapter = generator(refusing(401, {"error": {"code": "PermissionDenied", "message": "No."}}))

    with pytest.raises(GenerationError) as raised:
        read_all(adapter)

    assert PROMPT.message not in str(raised.value)

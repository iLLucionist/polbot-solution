import pytest
from openai.types.responses import ResponseCreatedEvent, ResponseUsage
from tests.model_stream import USAGE, response

from polbot.generation.generator import GenerationError
from polbot.generation.platform_signals import (
    filter_category,
    incomplete_end,
    token_counts,
    translate_event,
)
from polbot_contracts.audit_event import TokenCounts


def results(**filtered: bool) -> dict[str, object]:
    return {
        "content_filter_results": {
            name: {"filtered": value, "severity": "medium" if value else "safe"}
            for name, value in filtered.items()
        }
    }


def test_token_counts_include_the_reasoning_tokens() -> None:
    counts = token_counts(ResponseUsage.model_validate(USAGE))

    assert counts == TokenCounts(input_tokens=3000, output_tokens=400, reasoning_tokens=150)


def test_no_usage_gives_no_token_counts() -> None:
    assert token_counts(None) is None


def test_filter_category_lists_every_filtered_category_once_sorted() -> None:
    document = {
        "content_filters": [
            results(violence=True, hate=False),
            results(self_harm=True, violence=True),
        ]
    }

    assert filter_category(document) == "self_harm,violence"


def test_filter_category_is_none_without_content_filters() -> None:
    assert filter_category({"code": "content_filter"}) is None


def test_filter_category_is_none_when_nothing_is_filtered() -> None:
    assert filter_category({"content_filters": [results(hate=False)]}) is None


def test_filter_category_is_none_for_an_unexpected_shape() -> None:
    assert filter_category({"content_filters": "violence"}) is None


def test_answer_that_stopped_for_another_reason_is_a_generation_error() -> None:
    with pytest.raises(GenerationError):
        incomplete_end(response("incomplete", "max_messages"))


def test_event_the_port_has_no_use_for_gives_nothing() -> None:
    event = ResponseCreatedEvent(
        type="response.created", response=response("in_progress"), sequence_number=0
    )

    assert translate_event(event) is None

"""Translate what the Responses API reports into the events of the generation port (design §5.3).

Pure functions on the types of the OpenAI SDK: no I/O. The content filter category is
an Azure field the SDK does not type, `content_filters`; its shape is taken from
Microsoft's documentation of the Responses API and not yet seen in the sandbox.
"""

from collections.abc import Mapping
from typing import Any, cast

from openai import BadRequestError
from openai.types.responses import (
    Response,
    ResponseCompletedEvent,
    ResponseErrorEvent,
    ResponseFailedEvent,
    ResponseIncompleteEvent,
    ResponseStreamEvent,
    ResponseTextDeltaEvent,
    ResponseUsage,
)

from polbot.generation.generator import GenerationEnd, GenerationError, GenerationEvent, TextDelta
from polbot_contracts.audit_event import TokenCounts

# The error code of Azure OpenAI for a question the content filter stopped.
CONTENT_FILTER_CODE = "content_filter"


def token_counts(usage: ResponseUsage | None) -> TokenCounts | None:
    """Return the tokens of one call; None when the API reported no usage."""
    if usage is None:
        return None
    return TokenCounts(
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        reasoning_tokens=usage.output_tokens_details.reasoning_tokens,
    )


def as_mapping(value: object) -> Mapping[str, Any]:
    """Return the value as a mapping with string keys; an empty mapping for anything else."""
    return cast(Mapping[str, Any], value) if isinstance(value, Mapping) else {}


def filter_category(document: object) -> str | None:
    """Return the categories the content filter stopped, comma-separated and sorted.

    `document` is the error body or the extra fields of a response. Each entry of its
    `content_filters` holds `content_filter_results`, one result per category with
    `filtered`. None when the field is missing or no category is marked as filtered.
    """
    # Read the untyped Azure field step by step; anything unexpected gives no category.
    entries = as_mapping(document).get("content_filters")
    if not isinstance(entries, list):
        return None
    categories: set[str] = set()
    for entry in cast(list[object], entries):
        results = as_mapping(as_mapping(entry).get("content_filter_results"))
        categories |= {
            name for name, result in results.items() if as_mapping(result).get("filtered") is True
        }
    return ",".join(sorted(categories)) or None


def is_filtered_question(error: BadRequestError) -> bool:
    """Return whether a refused call means that the content filter stopped the question."""
    return error.code == CONTENT_FILTER_CODE


def filtered_question_end(error: BadRequestError) -> GenerationEnd:
    """Return the end of a call whose question the content filter stopped, before any text."""
    return GenerationEnd(
        status="content_filter_input",
        content_filter_category=filter_category(error.body),
        tokens=None,
    )


def incomplete_end(response: Response) -> GenerationEnd:
    """Return the end of an answer that stopped early: the output limit or the content filter.

    Raises:
        GenerationError: When it stopped for another reason, which is no platform signal.
    """
    reason = response.incomplete_details.reason if response.incomplete_details else None
    tokens = token_counts(response.usage)
    if reason == "max_output_tokens":
        return GenerationEnd(status="output_limit", content_filter_category=None, tokens=tokens)
    if reason == "content_filter":
        category = filter_category(response.model_extra)
        return GenerationEnd(
            status="content_filter_output", content_filter_category=category, tokens=tokens
        )
    raise GenerationError(f"the answer stopped early, reason {reason}")


def translate_event(event: ResponseStreamEvent) -> GenerationEvent | None:
    """Return the port event for one stream event; None for an event the port has no use for.

    Raises:
        GenerationError: When the stream reports that the call failed.
    """
    match event:
        case ResponseTextDeltaEvent():
            return TextDelta(event.delta)
        case ResponseCompletedEvent():
            return GenerationEnd(
                status="completed",
                content_filter_category=None,
                tokens=token_counts(event.response.usage),
            )
        case ResponseIncompleteEvent():
            return incomplete_end(event.response)
        case ResponseFailedEvent():
            code = event.response.error.code if event.response.error else None
            raise GenerationError(f"the model call failed, code {code}")
        case ResponseErrorEvent():
            raise GenerationError(f"the model stream reported an error, code {event.code}")
        case _:
            return None

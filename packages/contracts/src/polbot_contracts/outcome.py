"""The outcome of a turn and the reason behind it (design §5.3)."""

from typing import Literal

# The outcomes of M0-kern; rate_limited comes in M0-afronding, conflicting_information in M3.
Outcome = Literal["answered", "insufficient_information", "unauthorized", "error", "blocked"]

# The reasons of the table in design §5.3, grouped by outcome; answered has none.
OutcomeReason = Literal[
    "no_hits",
    "sentinel",
    "no_valid_citation",
    "no_text",
    "question_too_long",
    "unsupported_scope",
    "content_filter_input",
    "content_filter_output",
    "output_limit",
    "timeout",
    "dependency_error",
    "delivery_error",
    "other_tenant",
    "not_on_allowlist",
]

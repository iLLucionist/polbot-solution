"""The outcome of a turn and its reason (design §5.3), and the decision after the model call."""

from collections.abc import Mapping
from dataclasses import dataclass

from polbot.generation.generator import EndStatus
from polbot.settings import UserTexts
from polbot_contracts.outcome import Outcome, OutcomeReason


@dataclass(frozen=True)
class TurnOutcome:
    """How a turn ended: the outcome and its reason; only `answered` has no reason."""

    outcome: Outcome
    reason: OutcomeReason | None


ANSWERED = TurnOutcome("answered", None)

# Every reason of design §5.3 with the outcome it belongs to: the one place that pairs them.
OUTCOME_OF_REASON: Mapping[OutcomeReason, Outcome] = {
    "no_hits": "insufficient_information",
    "sentinel": "insufficient_information",
    "no_valid_citation": "insufficient_information",
    "no_text": "blocked",
    "question_too_long": "blocked",
    "unsupported_scope": "blocked",
    "content_filter_input": "blocked",
    "content_filter_output": "blocked",
    "output_limit": "error",
    "timeout": "error",
    "dependency_error": "error",
    "delivery_error": "error",
    "other_tenant": "unauthorized",
    "not_on_allowlist": "unauthorized",
}


def outcome_for(reason: OutcomeReason) -> TurnOutcome:
    """Return the outcome the reason belongs to, with that reason."""
    return TurnOutcome(OUTCOME_OF_REASON[reason], reason)


def decide_generation_outcome(
    status: EndStatus, sentinel: bool, valid_citations: int
) -> TurnOutcome:
    """Return the outcome of a turn whose model call ended with `status`.

    The platform signals go first: a filtered or cut-off answer is no answer, whatever it
    starts with. Then the sentinel, then the citation check (design §5.3, §5.4).
    """
    # Every status other than completed has the name of its outcome reason.
    if status != "completed":
        return outcome_for(status)
    if sentinel:
        return outcome_for("sentinel")
    if valid_citations == 0:
        return outcome_for("no_valid_citation")
    return ANSWERED


def notice_for(outcome: TurnOutcome, texts: UserTexts) -> str | None:
    """Return the fixed text the user sees for how the turn ended; None for `answered`."""
    if outcome.reason is None:
        return None

    # One text per case of design §5.3 that needs its own; the rest share the general one.
    notices: Mapping[OutcomeReason, str] = {
        "no_hits": texts.insufficient_information,
        "sentinel": texts.insufficient_information,
        "no_valid_citation": texts.not_grounded,
        "no_text": texts.blocked_no_text,
        "question_too_long": texts.blocked_question_too_long,
        "unsupported_scope": texts.blocked_unsupported_scope,
        "content_filter_input": texts.blocked_content_filter_input,
        "content_filter_output": texts.blocked_content_filter_output,
        "output_limit": texts.error_output_limit,
        "timeout": texts.error,
        "dependency_error": texts.error,
        "delivery_error": texts.error,
        "other_tenant": texts.unauthorized,
        "not_on_allowlist": texts.unauthorized,
    }
    return notices[outcome.reason]

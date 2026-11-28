"""The audit event of one turn: one JSONL line per turn (design §15.1, §15.3)."""

from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from polbot_contracts.channel import Channel
from polbot_contracts.outcome import Outcome, OutcomeReason


class AuditSource(BaseModel):
    """One chunk the model was given, with its search score and whether the answer cites it.

    It names the chunk and its document, never a read link (design §13.7).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    number: int = Field(ge=1, description="Fragment number [n] in the prompt.")
    chunk_id: str
    source_id: str
    score: float
    cited: bool


class CitationCounts(BaseModel):
    """Valid and invalid citation numbers in the answer, and the citation coverage (design §5.4)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    valid: int = Field(ge=0)
    invalid: int = Field(ge=0)
    coverage: float = Field(ge=0, le=1, description="Share of the sentences that carry a citation.")


class Versions(BaseModel):
    """What produced the answer: image, prompt, model deployment, index and corpus."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    image: str | None = Field(description="Image tag, the commit (design §12.4); None locally.")
    prompt: str
    model_deployment: str
    index_name: str
    corpus_commit: str | None = Field(description="Corpus commit of the hits; None without hits.")


class Timings(BaseModel):
    """Time per step of the turn in milliseconds; None for a step the turn did not reach."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    authorization_ms: int | None
    retrieval_ms: int | None
    first_token_ms: int | None = Field(description="From the model call to its first token.")
    generation_ms: int | None
    delivery_ms: int | None
    total_ms: int


class TokenCounts(BaseModel):
    """Tokens the chat model reported for one call."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0, description="Includes the reasoning tokens.")
    reasoning_tokens: int | None = Field(ge=0, description="None when the API does not report it.")


class AuditEvent(BaseModel):
    """One turn as the audit trail records it; the schema is final in M0-kern.

    M0-kern records the Entra object ID as user reference; M0-afronding changes
    `user_ref_type` to `pseudonym` and keeps the format (design §15.3).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    # What this line is.
    schema_version: Literal[1] = 1
    event_type: Literal["turn"] = "turn"
    timestamp: AwareDatetime

    # Which turn, through which channel, from whom.
    request_id: str
    conversation_id: str
    turn_id: str
    channel: Channel
    user_ref: str
    user_ref_type: Literal["object_id"] = "object_id"

    # What was asked and answered, and how the turn ended.
    question: str
    answer: str = Field(description="Text the model produced; empty when no model was called.")
    outcome: Outcome
    outcome_reason: OutcomeReason | None = Field(description="None only for answered.")
    content_filter_category: str | None
    channel_message_id: str | None = Field(description="None when the final message failed.")

    # What the answer rests on.
    sources: tuple[AuditSource, ...]
    entitlements: tuple[str, ...]
    citations: CitationCounts | None = Field(description="None when the model gave no answer.")

    # What produced it, and what it cost in time and tokens.
    versions: Versions
    timings: Timings
    tokens: TokenCounts | None = Field(description="None when no model was called.")

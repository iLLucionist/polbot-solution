"""Contracts of a turn: the cited source, and the request and answer of `/v1/chat` (§5.2)."""

from pydantic import BaseModel, ConfigDict, Field

from polbot_contracts.outcome import Outcome, OutcomeReason


class Citation(BaseModel):
    """One valid source of an answer, under the fragment number the answer cites it with.

    The channel shortens title and content to what it can show (design §4.1).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    number: int = Field(ge=1, description="Fragment number [n] in the answer text.")
    title: str
    section: str | None
    page: int | None
    content: str = Field(description="Text of the cited chunk.")
    url: str = Field(description="Link to the document: source_url or a short-lived read link.")


class ChatRequest(BaseModel):
    """The request of `POST /v1/chat`.

    The question is not checked here: an empty or too long question is a turn with
    outcome `blocked` (design §5.2 step 4).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    question: str
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    """The JSON answer of `POST /v1/chat`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    answer: str
    citations: tuple[Citation, ...]
    follow_up_questions: tuple[str, ...] = Field(
        description="Complete questions to ask next; only for answered (design §5.4 point 7)."
    )
    outcome: Outcome
    outcome_reason: OutcomeReason | None = Field(description="None only for answered.")
    turn_id: str

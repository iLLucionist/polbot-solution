"""The record of one turn while it runs, and the audit event built from it (design §15.1)."""

from dataclasses import dataclass
from datetime import datetime

from polbot.auth.principal import Principal
from polbot.conversation.session import Turn, same_question
from polbot.generation.generator import GenerationEnd
from polbot.generation.grounded_prompt import prompt_version
from polbot.generation.rewrite import Rewrite
from polbot.retrieval.retriever import Hit
from polbot.services.citations import CitationCheck
from polbot.services.outcome import TurnOutcome
from polbot.settings import Settings
from polbot_contracts.audit_event import AuditEvent, AuditSource, Timings, TokenCounts, Versions


@dataclass
class TurnRecord:
    """What one turn has learned so far; its audit event is built from it however the turn ends.

    The one mutable object of a turn: `ChatService` fills it step by step, so a turn that an
    error or the time limit cuts off still records what it reached. A time is None until its
    step has finished. The record holds no `Citation`, so a read link cannot reach the audit
    event (design §13.7).
    """

    # Known at the start of the turn.
    started: datetime
    request_id: str
    conversation_id: str
    turn_id: str
    principal: Principal
    question: str

    # What the steps found: `hits` are the ones the model was given, `answer` is every
    # piece of text the model produced, the block of follow-up questions included.
    # `streamed` says whether any of it went to the channel, `sent_chars` how many
    # characters of the answer the channel has.
    entitlements: tuple[str, ...] = ()
    hits: tuple[Hit, ...] = ()
    answer: str = ""
    streamed: bool = False
    sent_chars: int = 0
    end: GenerationEnd | None = None
    citation_check: CitationCheck | None = None
    channel_message_id: str | None = None

    # The session (design §5.5): `session_turns` is None until the session is read, which
    # no turn without a store or that failed the checks does; empty for a new or expired
    # session. `session_expired` says the turn began a new session after an expired one.
    # `rewrite` is what the rewrite step gave; None when it did not run or raised.
    session_turns: tuple[Turn, ...] | None = None
    session_expired: bool = False
    rewrite: Rewrite | None = None

    # How long each finished step took, in milliseconds.
    authorization_ms: int | None = None
    rewrite_ms: int | None = None
    retrieval_ms: int | None = None
    first_token_ms: int | None = None
    generation_ms: int | None = None
    delivery_ms: int | None = None

    @property
    def cited(self) -> tuple[int, ...]:
        """Return the valid citation numbers of the answer; empty when no citation check ran."""
        return self.citation_check.valid if self.citation_check else ()

    @property
    def search_question(self) -> str:
        """Return the question to search with: the rewritten one, else the question as asked.

        The answer model never gets it: it gets the question as asked (design §5.5).
        """
        return self.rewrite.question if self.rewrite else self.question

    @property
    def question_changed(self) -> bool:
        """Return whether the rewrite step gave another question than the one asked.

        Case and whitespace do not count (design §5.5).
        """
        return self.rewrite is not None and not same_question(self.rewrite.question, self.question)


def elapsed_ms(start: datetime, end: datetime) -> int:
    """Return the time from `start` to `end` in whole milliseconds."""
    return round((end - start).total_seconds() * 1000)


def audit_sources(hits: tuple[Hit, ...], cited: tuple[int, ...]) -> tuple[AuditSource, ...]:
    """Return the hits as the audit event records them, numbered from 1 as in the prompt."""
    return tuple(
        AuditSource(
            number=number,
            chunk_id=hit.chunk.id,
            source_id=hit.chunk.source_id,
            score=hit.score,
            cited=number in cited,
        )
        for number, hit in enumerate(hits, start=1)
    )


def rewrite_tokens(rewrite: Rewrite | None) -> TokenCounts | None:
    """Return the tokens of the rewrite step, added up over its calls; None when none was reported.

    The reasoning tokens are the sum of what the calls reported; None when none reported them.
    """
    reported = [end.tokens for end in rewrite.ends if end.tokens] if rewrite else []
    if not reported:
        return None
    reasoning = [
        tokens.reasoning_tokens for tokens in reported if tokens.reasoning_tokens is not None
    ]
    return TokenCounts(
        input_tokens=sum(tokens.input_tokens for tokens in reported),
        output_tokens=sum(tokens.output_tokens for tokens in reported),
        reasoning_tokens=sum(reasoning) if reasoning else None,
    )


def filter_category(turn: TurnRecord) -> str | None:
    """Return the content filter category that stopped a call of this turn; None when none did.

    The answer call comes after the rewrite step, so its end counts when there is one.
    """
    if turn.end is not None:
        return turn.end.content_filter_category
    return turn.rewrite.end.content_filter_category if turn.rewrite else None


def versions(turn: TurnRecord, settings: Settings) -> Versions:
    """Return what produced the answer; the corpus commit is the one of the first hit.

    The index is rebuilt as a whole, so every hit carries the same commit (design §13.2).
    """
    return Versions(
        image=settings.image_tag,
        prompt=prompt_version(settings.grounded_prompt),
        rewrite_prompt=prompt_version(settings.rewrite_prompt),
        model_deployment=settings.chat_deployment_name,
        index_name=settings.search_index_name,
        corpus_commit=turn.hits[0].chunk.corpus_commit if turn.hits else None,
    )


def timings(turn: TurnRecord, ended: datetime) -> Timings:
    """Return the time per finished step, and the total from the start of the turn to `ended`."""
    return Timings(
        authorization_ms=turn.authorization_ms,
        rewrite_ms=turn.rewrite_ms,
        retrieval_ms=turn.retrieval_ms,
        first_token_ms=turn.first_token_ms,
        generation_ms=turn.generation_ms,
        delivery_ms=turn.delivery_ms,
        total_ms=elapsed_ms(turn.started, ended),
    )


def audit_event(
    turn: TurnRecord, outcome: TurnOutcome, ended: datetime, settings: Settings
) -> AuditEvent:
    """Return the audit event of a turn that ended with `outcome` at `ended`.

    The citation counts are there only when the citation check ran: for a completed answer
    that is no sentinel. The rewritten question is empty and the cost of the rewrite step
    None when that step did not run or raised.
    """
    return AuditEvent(
        timestamp=turn.started,
        request_id=turn.request_id,
        conversation_id=turn.conversation_id,
        turn_id=turn.turn_id,
        channel=turn.principal.channel,
        user_ref=turn.principal.object_id,
        question=turn.question,
        rewritten_question=turn.rewrite.question if turn.rewrite else "",
        answer=turn.answer,
        outcome=outcome.outcome,
        outcome_reason=outcome.reason,
        content_filter_category=filter_category(turn),
        channel_message_id=turn.channel_message_id,
        sources=audit_sources(turn.hits, turn.cited),
        entitlements=turn.entitlements,
        citations=turn.citation_check.counts if turn.citation_check else None,
        versions=versions(turn, settings),
        timings=timings(turn, ended),
        tokens=turn.end.tokens if turn.end else None,
        rewrite_tokens=rewrite_tokens(turn.rewrite),
        rewrite_calls=turn.rewrite.attempts if turn.rewrite else None,
    )

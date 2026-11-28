"""`ChatService`: runs one turn, from the access check to the audit event (design §5.2)."""

import asyncio
import logging
import traceback
from collections.abc import Awaitable, Callable
from contextlib import aclosing
from datetime import datetime
from pathlib import Path

from polbot.audit.sink import AuditSink
from polbot.auth.access import AccessDenied, AuthorizationService
from polbot.auth.principal import Principal
from polbot.generation.follow_up import answer_text, follow_up_questions, visible_text
from polbot.generation.generator import GenerationEnd, GenerationError, Generator, Prompt
from polbot.generation.grounded_prompt import build_prompt
from polbot.generation.sentinel import check_sentinel
from polbot.models.chat import Citation
from polbot.retrieval.retriever import Hit, Retriever
from polbot.retrieval.selection import select_hits
from polbot.retrieval.source_link import SourceLinkProvider
from polbot.services.citations import check_citations
from polbot.services.final_answer import final_answer
from polbot.services.input_check import check_input
from polbot.services.outcome import ANSWERED, TurnOutcome, decide_generation_outcome, outcome_for
from polbot.services.response_channel import DeliveryError, FinalAnswer, ResponseChannel
from polbot.services.turn_record import TurnRecord, audit_event, elapsed_ms
from polbot.settings import Settings
from polbot_contracts.outcome import OutcomeReason

logger = logging.getLogger(__name__)

# The folder our own code is in, on a workstation and in the image.
_OWN_PACKAGE = "polbot"


def failure_reason(error: Exception, deadline_passed: bool) -> OutcomeReason:
    """Return the outcome reason of a turn whose steps were cut off by `error`.

    A passed time limit goes first: whatever error surfaced then, the turn timed out. An
    error that is not a failed delivery counts as a failed dependency, also a fault of our
    own: design §5.3 has no reason of its own for that.
    """
    if deadline_passed:
        return "timeout"
    if isinstance(error, DeliveryError):
        return "delivery_error"
    return "dependency_error"


def error_location(error: Exception) -> str:
    """Return where `error` came from, as `file.py:line in function`, without its message.

    The place is the deepest frame in our own code, so an error raised in a library is
    named by the line of ours that called it; without such a frame it is the deepest frame.
    For a passed time limit this is the line in `handle` that sets the limit: the timings
    in the audit event show which step did not finish.
    """
    frames = traceback.extract_tb(error.__traceback__)
    if not frames:
        return "unknown place"
    own = [frame for frame in frames if _OWN_PACKAGE in Path(frame.filename).parts]
    frame = (own or frames)[-1]
    return f"{Path(frame.filename).name}:{frame.lineno} in {frame.name}"


def log_failure(turn_id: str, reason: OutcomeReason | None, error: Exception) -> None:
    """Log that a turn failed: its ID, the reason, and the type and place of the error.

    Never the message of the error: it may hold question text or a read link. An error
    that was raised from another one is named by that cause: there it went wrong.
    """
    source = error.__cause__ if isinstance(error.__cause__, Exception) else error
    logger.error(
        "turn %s failed: %s (%s at %s)",
        turn_id,
        reason,
        type(source).__name__,
        error_location(source),
    )


async def deliver_part(sending: Awaitable[None]) -> None:
    """Await a status update or a piece of answer text that the channel is sending.

    Raises:
        DeliveryError: When the channel fails, with whatever error: a fault of the channel
            itself is a failed delivery too (design §5.3).
    """
    try:
        await sending
    except DeliveryError:
        raise
    except Exception as error:
        raise DeliveryError("the channel failed to deliver") from error


class ChatService:
    """Runs a turn on its ports; every channel hands it a message and a `ResponseChannel`."""

    def __init__(
        self,
        settings: Settings,
        authorization: AuthorizationService,
        retriever: Retriever,
        generator: Generator,
        source_links: SourceLinkProvider,
        audit: AuditSink,
        now: Callable[[], datetime],
        new_id: Callable[[], str],
    ) -> None:
        """Keep the settings, the ports, the clock and the ID generator.

        `now` returns the current time with a time zone; `new_id` a new unique ID on every call.
        """
        self.settings = settings
        self.authorization = authorization
        self.retriever = retriever
        self.generator = generator
        self.source_links = source_links
        self.audit = audit
        self.now = now
        self.new_id = new_id

    async def handle(
        self,
        principal: Principal,
        question: str,
        channel: ResponseChannel,
        conversation_id: str | None = None,
    ) -> str:
        """Run one turn and return its turn ID.

        However the turn goes, it ends with exactly one `send_final`, one outcome and one
        audit event, also on an error and when `turnTimeoutSeconds` passes (design §5.2).
        A task that is cancelled from outside falls outside this: the channel adapter waits
        for running turns at shutdown (design §6, keuze 10).

        Without a `conversation_id` of the channel the turn gets a new one.
        """
        # Start the record of this turn (design §5.2 step 2).
        turn = TurnRecord(
            started=self.now(),
            request_id=self.new_id(),
            conversation_id=conversation_id or self.new_id(),
            turn_id=self.new_id(),
            principal=principal,
            question=question,
        )

        # Run the steps under the time limit. Any error becomes an outcome, a fault of our
        # own included: the turn must still close.
        citations: tuple[Citation, ...] = ()
        deadline = asyncio.timeout(self.settings.turn_timeout_seconds)
        try:
            async with deadline:
                outcome, citations = await self._run_steps(turn, channel)
        except Exception as error:
            outcome = outcome_for(failure_reason(error, deadline.expired()))
            log_failure(turn.turn_id, outcome.reason, error)

        # Send the one final message. It is outside the time limit: a send that the limit
        # cut off halfway would leave unknown whether the message arrived.
        follow_ups = follow_up_questions(
            turn.answer,
            self.settings.max_follow_up_questions,
            self.settings.max_follow_up_question_chars,
        )
        final = final_answer(
            outcome, citations, follow_ups, turn.streamed, self.settings.user_texts
        )
        outcome = await self._deliver(turn, channel, final, outcome)

        # Write the one audit event, after the answer went out (design §15.2).
        await self.audit.write(audit_event(turn, outcome, self.now(), self.settings))
        return turn.turn_id

    async def _run_steps(
        self, turn: TurnRecord, channel: ResponseChannel
    ) -> tuple[TurnOutcome, tuple[Citation, ...]]:
        """Run steps 3 to 10 of design §5.2; return the outcome and the sources of an answer."""
        settings = self.settings

        # Access first: nothing else of a refused sender is processed.
        started = self.now()
        access = await self.authorization.authorize(turn.principal)
        turn.authorization_ms = elapsed_ms(started, self.now())
        if isinstance(access, AccessDenied):
            return outcome_for(access.reason), ()
        turn.entitlements = access.entitlements

        # The own input check, then the status update: a refused message never gets one.
        refusal = check_input(
            turn.principal.channel,
            turn.question,
            settings.allowed_channels,
            settings.max_question_chars,
        )
        if refusal is not None:
            return outcome_for(refusal), ()
        await deliver_part(channel.send_status(settings.user_texts.status))

        # Search with the entitlements; zero hits end the turn without a model call.
        hits = await self._search(turn)
        if not hits:
            return outcome_for("no_hits"), ()

        # Let the model answer from the hits; only an answered turn gets sources.
        outcome = await self._generate(turn, channel)
        if outcome != ANSWERED:
            return outcome, ()
        return outcome, await self._cite(turn)

    async def _search(self, turn: TurnRecord) -> tuple[Hit, ...]:
        """Search with the turn's entitlements and keep the hits that go to the model."""
        started = self.now()
        candidates = await self.retriever.search(turn.question, turn.entitlements)
        turn.hits = select_hits(
            candidates, self.settings.top_k, self.settings.max_chunks_per_source
        )
        turn.retrieval_ms = elapsed_ms(started, self.now())
        return turn.hits

    async def _generate(self, turn: TurnRecord, channel: ResponseChannel) -> TurnOutcome:
        """Ask the model, stream its answer and decide the outcome (design §5.2 steps 8 to 10)."""
        # Give the model the hits as numbered fragments and stream what it answers.
        prompt = build_prompt(self.settings.grounded_prompt, turn.question, turn.hits)
        end = await self._stream_answer(turn, channel, prompt)

        # Only a completed answer that is no sentinel has citations to check (design §5.3).
        # A held-back end that did not become the marker goes out first. The block of
        # follow-up questions counts for no citation (design §5.4 point 7).
        sentinel = check_sentinel(turn.answer)
        if end.status == "completed" and sentinel != "sentinel":
            if sentinel == "answer":
                await self._send_shown(turn, channel, answer_text(turn.answer))
            turn.citation_check = check_citations(answer_text(turn.answer), len(turn.hits))
        return decide_generation_outcome(end.status, sentinel == "sentinel", len(turn.cited))

    async def _stream_answer(
        self, turn: TurnRecord, channel: ResponseChannel, prompt: Prompt
    ) -> GenerationEnd:
        """Stream the model's answer to the channel and return how the call ended.

        The start of the answer is held back until it is clear that it is no sentinel, and
        then sent as one piece; of an answer that starts with the sentinel nothing is sent
        (design §5.4 point 3). The block of follow-up questions is never sent, and an end
        that can still become its marker is held back (design §5.4 point 7).

        Raises:
            GenerationError: When the stream stops without its end event.
        """
        # Close the stream whatever ends the reading, so the model call never stays open.
        started = self.now()
        async with aclosing(self.generator.stream(prompt)) as events:
            async for event in events:
                # The end event says how the call ended and what it cost.
                if isinstance(event, GenerationEnd):
                    turn.end = event
                    turn.generation_ms = elapsed_ms(started, self.now())
                    continue

                # Keep every piece of text for the audit event, whatever happens to the turn.
                if turn.first_token_ms is None:
                    turn.first_token_ms = elapsed_ms(started, self.now())
                turn.answer += event.text

                # Pass on what may be shown, once it is clear that the answer is no sentinel.
                if check_sentinel(turn.answer) == "answer":
                    await self._send_shown(turn, channel, visible_text(turn.answer))

        if turn.end is None:
            raise GenerationError("the model stream stopped without an end event")
        return turn.end

    async def _send_shown(self, turn: TurnRecord, channel: ResponseChannel, shown: str) -> None:
        """Send the part of `shown` that the channel does not have yet, when there is one.

        `shown` is the answer text that may be shown so far; it starts with what was sent.
        `streamed` and `sent_chars` are set before the send: a send that fails or is cut
        off may still have shown text.
        """
        added = shown[turn.sent_chars :]
        if not added:
            return
        turn.streamed = True
        turn.sent_chars = len(shown)
        await deliver_part(channel.send_delta(added))

    async def _cite(self, turn: TurnRecord) -> tuple[Citation, ...]:
        """Return the sources the answer validly cites, each with the link to its document."""
        citations: list[Citation] = []
        for number in turn.cited:
            chunk = turn.hits[number - 1].chunk
            url = await self.source_links.link(chunk)
            citations.append(
                Citation(
                    number=number,
                    title=chunk.title,
                    section=chunk.section,
                    page=chunk.page,
                    content=chunk.content,
                    url=url,
                )
            )
        return tuple(citations)

    async def _deliver(
        self, turn: TurnRecord, channel: ResponseChannel, final: FinalAnswer, outcome: TurnOutcome
    ) -> TurnOutcome:
        """Send the final message once and return the outcome of the turn after it.

        A delivery that fails makes the outcome `error` with reason `delivery_error`, whatever
        it was; there is no second attempt (design §5.2).
        """
        started = self.now()
        try:
            receipt = await channel.send_final(final)
        except Exception as error:
            log_failure(turn.turn_id, "delivery_error", error)
            return outcome_for("delivery_error")
        turn.channel_message_id = receipt.message_id
        turn.delivery_ms = elapsed_ms(started, self.now())
        return outcome

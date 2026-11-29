"""`ChatService`: runs one turn, from the access check to the audit event (design §5.2)."""

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import aclosing
from datetime import datetime, timedelta

from polbot.audit.sink import AuditSink
from polbot.auth.access import AccessDenied, AuthorizationService
from polbot.auth.principal import Principal
from polbot.conversation.session import (
    Turn,
    has_expired,
    session_after_turn,
    turn_to_keep,
    was_suggested,
)
from polbot.conversation.store import ConversationStore
from polbot.generation.follow_up import answer_text, follow_up_questions, visible_text
from polbot.generation.generator import GenerationEnd, GenerationError, Generator, Prompt
from polbot.generation.grounded_prompt import build_conversation_prompt, build_prompt
from polbot.generation.rewrite import check_rewritten_question, rewrite_question
from polbot.generation.rewrite_prompt import build_rewrite_prompt
from polbot.generation.sentinel import check_sentinel
from polbot.models.chat import Citation
from polbot.retrieval.retriever import Hit, Retriever
from polbot.retrieval.selection import select_hits
from polbot.retrieval.source_link import SourceLinkProvider
from polbot.services.citations import check_citations, without_citations
from polbot.services.failure import failure_reason, log_failure
from polbot.services.final_answer import final_answer, with_new_conversation_line
from polbot.services.input_check import check_input
from polbot.services.outcome import ANSWERED, TurnOutcome, decide_generation_outcome, outcome_for
from polbot.services.response_channel import DeliveryError, FinalAnswer, ResponseChannel
from polbot.services.turn_record import TurnRecord, audit_event, elapsed_ms
from polbot.settings import Settings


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
        rewriter: Generator,
        conversations: ConversationStore | None,
        source_links: SourceLinkProvider,
        audit: AuditSink,
        now: Callable[[], datetime],
        new_id: Callable[[], str],
    ) -> None:
        """Keep the settings, the ports, the clock and the ID generator.

        `rewriter` is the rewrite call, which asks for its JSON format (design §5.5).
        `conversations` is None with `conversationState: "off"`: then no turn has a session.
        `now` returns the current time with a time zone; `new_id` a new unique ID on every call.
        """
        self.settings = settings
        self.authorization = authorization
        self.retriever = retriever
        self.generator = generator
        self.rewriter = rewriter
        self.conversations = conversations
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

        Without a `conversation_id` of the channel the turn gets a new one, and no session.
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

        # A session needs the conversation of the channel: an ID made here is never asked
        # under again, so a session under it would only fill memory.
        conversations = self.conversations if conversation_id else None

        # Run the steps under the time limit. Any error becomes an outcome, a fault of our
        # own included: the turn must still close.
        citations: tuple[Citation, ...] = ()
        deadline = asyncio.timeout(self.settings.turn_timeout_seconds)
        try:
            async with deadline:
                outcome, citations = await self._run_steps(turn, channel, conversations)
        except Exception as error:
            outcome = outcome_for(failure_reason(error, deadline.expired()))
            log_failure(turn.turn_id, outcome.reason, error)

        # Send the one final message. It is outside the time limit of the steps and has
        # a limit of its own, so a channel that hangs cannot hold the conversation.
        final = self._final(turn, outcome, citations)
        outcome = await self._deliver(turn, channel, final, outcome)

        # Write the one audit event, after the answer went out (design §15.2), then the
        # session (design §5.2 step 11).
        await self.audit.write(audit_event(turn, outcome, self.now(), self.settings))
        await self._keep_turn(turn, outcome, conversations)
        return turn.turn_id

    async def _run_steps(
        self, turn: TurnRecord, channel: ResponseChannel, conversations: ConversationStore | None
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

        # With a session: read it, and rewrite a question that follows earlier turns (design
        # §5.2 step 5). A question PolBot suggested itself is complete and goes on as asked.
        # The rewritten question serves only the search; the answer model gets the question
        # as asked.
        if conversations is not None:
            await self._read_session(turn, conversations)
        if turn.session_turns and not was_suggested(turn.question, turn.session_turns):
            stopped = await self._rewrite(turn, turn.session_turns)
            if stopped is not None:
                return stopped, ()
            await self._show_reading(turn, channel)

        # Search with the entitlements; zero hits end the turn without a model call.
        hits = await self._search(turn)
        if not hits:
            return outcome_for("no_hits"), ()

        # Let the model answer from the hits; only an answered turn gets sources.
        outcome = await self._generate(turn, channel)
        if outcome != ANSWERED:
            return outcome, ()
        return outcome, await self._cite(turn)

    async def _read_session(self, turn: TurnRecord, conversations: ConversationStore) -> None:
        """Read the session of this user in this conversation into the turn.

        An expired session counts as none, and the turn remembers that it replaces one. Expiry
        is judged at the time of the question (design §5.5).
        """
        session = await conversations.read(turn.conversation_id, turn.principal.object_id)
        timeout = timedelta(minutes=self.settings.session_timeout_minutes)
        turn.session_expired = session is not None and has_expired(session, turn.started, timeout)
        turn.session_turns = () if session is None or turn.session_expired else session.turns

    async def _rewrite(self, turn: TurnRecord, turns: tuple[Turn, ...]) -> TurnOutcome | None:
        """Rewrite the question with the turns of its session; return an outcome that ends the turn.

        None when the turn goes on with the rewritten question. The duration covers both calls
        of a second try.

        Raises:
            GenerationError: When a call fails, or gives no JSON or no usable question.
        """
        started = self.now()
        prompt = build_rewrite_prompt(self.settings.rewrite_prompt, turns, turn.question)
        turn.rewrite = await rewrite_question(self.rewriter, prompt, turn.question)
        turn.rewrite_ms = elapsed_ms(started, self.now())

        # The content filter ends the turn as blocked; a call without a usable question
        # counts as failed, like any failed step (design §5.5).
        status = turn.rewrite.end.status
        if status in ("content_filter_input", "content_filter_output"):
            return outcome_for(status)
        check_rewritten_question(turn.rewrite, self.settings.max_question_chars)
        return None

    async def _show_reading(self, turn: TurnRecord, channel: ResponseChannel) -> None:
        """Send the line that says what is searched with, when it is not the question as asked.

        The line is no answer text: it sets neither `streamed` nor `sent_chars`, so it never
        makes the final message replace streamed text (design §5.5).

        Raises:
            DeliveryError: When the channel fails to deliver the line.
        """
        if turn.question_changed:
            line = f"{self.settings.user_texts.question_as_read} {turn.search_question}\n\n"
            await deliver_part(channel.send_delta(line))

    async def _search(self, turn: TurnRecord) -> tuple[Hit, ...]:
        """Search with the turn's entitlements and keep the hits that go to the model."""
        started = self.now()
        candidates = await self.retriever.search(turn.search_question, turn.entitlements)
        turn.hits = select_hits(
            candidates, self.settings.top_k, self.settings.max_chunks_per_source
        )
        turn.retrieval_ms = elapsed_ms(started, self.now())
        return turn.hits

    async def _generate(self, turn: TurnRecord, channel: ResponseChannel) -> TurnOutcome:
        """Ask the model, stream its answer and decide the outcome (design §5.2 steps 8 to 10)."""
        # Give the model the hits as numbered fragments, the earlier turns if there are any and
        # the question as asked, and stream what it answers.
        end = await self._stream_answer(turn, channel, self._answer_prompt(turn))

        # Only a completed answer that is no sentinel has citations to check (design §5.3).
        # A held-back end that did not become the marker goes out first. The block of
        # follow-up questions counts for no citation (design §5.4 point 7).
        sentinel = check_sentinel(turn.answer)
        if end.status == "completed" and sentinel != "sentinel":
            if sentinel == "answer":
                await self._send_shown(turn, channel, answer_text(turn.answer))
            turn.citation_check = check_citations(answer_text(turn.answer), len(turn.hits))
        return decide_generation_outcome(end.status, sentinel == "sentinel", len(turn.cited))

    def _answer_prompt(self, turn: TurnRecord) -> Prompt:
        """Return the prompt of the answer call, always with the question as asked.

        With earlier turns in the session the conversation goes along, behind its own rules;
        without them the prompt is that of a single question (design §5.4 points 1 and 2).
        """
        settings = self.settings
        if not turn.session_turns:
            return build_prompt(settings.grounded_prompt, turn.question, turn.hits)
        return build_conversation_prompt(
            settings.grounded_prompt,
            settings.conversation_prompt,
            turn.session_turns,
            turn.question,
            turn.hits,
        )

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

    def _final(
        self, turn: TurnRecord, outcome: TurnOutcome, citations: tuple[Citation, ...]
    ) -> FinalAnswer:
        """Return the closing message, with the line about a new conversation when it is due.

        It is due when the turn began a new session after an expired one (design §5.5).
        """
        settings = self.settings
        follow_ups = follow_up_questions(
            turn.answer, settings.max_follow_up_questions, settings.max_follow_up_question_chars
        )
        final = final_answer(outcome, citations, follow_ups, turn.streamed, settings.user_texts)
        if turn.session_expired:
            return with_new_conversation_line(final, settings.user_texts.new_conversation)
        return final

    async def _keep_turn(
        self, turn: TurnRecord, outcome: TurnOutcome, conversations: ConversationStore | None
    ) -> None:
        """Write the session back after the turn (design §5.2 step 11).

        Only a turn whose session was read writes: one that passed the access check and the
        input check. It moves the time of the session to that of the question, and adds itself
        when its outcome is kept, with the question as asked, the answer as shown without its
        citation numbers and the follow-up questions that `_final` gave the channel.
        """
        if conversations is None or turn.session_turns is None:
            return
        settings = self.settings
        offered = follow_up_questions(
            turn.answer, settings.max_follow_up_questions, settings.max_follow_up_question_chars
        )
        answer = without_citations(answer_text(turn.answer))
        kept = turn_to_keep(outcome.outcome, turn.question, answer, offered)
        session = session_after_turn(
            turn.session_turns, kept, turn.started, settings.conversation_state_turns
        )
        await conversations.write(turn.conversation_id, turn.principal.object_id, session)

    async def _deliver(
        self, turn: TurnRecord, channel: ResponseChannel, final: FinalAnswer, outcome: TurnOutcome
    ) -> TurnOutcome:
        """Send the final message once and return the outcome of the turn after it.

        A delivery that fails makes the outcome `error` with reason `delivery_error`, whatever
        it was; there is no second attempt (design §5.2). So does a delivery that takes longer
        than `finalMessageTimeoutSeconds`: it is cut off, and whether the message arrived is
        then unknown, so the turn keeps no message ID.
        """
        started = self.now()
        try:
            async with asyncio.timeout(self.settings.final_message_timeout_seconds):
                receipt = await channel.send_final(final)
        except Exception as error:
            log_failure(turn.turn_id, "delivery_error", error)
            return outcome_for("delivery_error")
        turn.channel_message_id = receipt.message_id
        turn.delivery_ms = elapsed_ms(started, self.now())
        return outcome

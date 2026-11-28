import logging
import re
from collections.abc import Callable
from pathlib import Path

import pytest
from tests.chat_turn import (
    ANSWER,
    ANSWER_CALL,
    CAO,
    HITS,
    PRINCIPAL,
    QUESTION,
    START,
    TOKENS,
    Fakes,
    model_call,
    only_event,
    only_final,
    run_turn,
)
from tests.fakes.authorization_service import FakeAuthorizationService
from tests.fakes.generator import FakeGenerator
from tests.fakes.response_channel import FakeResponseChannel
from tests.fakes.retriever import FakeRetriever
from tests.fakes.source_link_provider import FakeSourceLinkProvider

from polbot.auth.access import AccessDenied
from polbot.generation.generator import GenerationError
from polbot.generation.grounded_prompt import prompt_version
from polbot.models.chat import Citation
from polbot.retrieval.retriever import Hit
from polbot.retrieval.security_filter import security_filter
from polbot.services.chat_service import error_location, failure_reason
from polbot.services.response_channel import DeliveryError, DeliveryReceipt, FinalAnswer
from polbot.settings import Settings, read_application_config
from polbot_contracts.audit_event import (
    AuditEvent,
    AuditSource,
    CitationCounts,
    Timings,
    Versions,
)

MakeSettings = Callable[..., Settings]


class BrokenRetriever(FakeRetriever):
    """A retriever with a fault of its own: it raises an error that is no `RetrievalError`."""

    async def search(self, question: str, entitlements: tuple[str, ...]) -> tuple[Hit, ...]:
        raise RuntimeError(f"cannot search for {question}")


class StreamWatchingChannel(FakeResponseChannel):
    """Fails every delta, and notes at the final message whether the model stream was closed."""

    def __init__(self, generator: FakeGenerator) -> None:
        super().__init__(fails_on=frozenset({"send_delta"}))
        self.generator = generator
        self.stream_closed_at_final: bool | None = None

    async def send_final(self, answer: FinalAnswer) -> DeliveryReceipt:
        self.stream_closed_at_final = self.generator.closed
        return await super().send_final(answer)


def test_passed_time_limit_is_a_timeout_whatever_the_error() -> None:
    assert failure_reason(GenerationError("cut off"), deadline_passed=True) == "timeout"


def test_failed_delivery_is_a_delivery_error() -> None:
    assert failure_reason(DeliveryError("no stream"), deadline_passed=False) == "delivery_error"


def test_any_other_error_is_a_dependency_error() -> None:
    assert failure_reason(RuntimeError("bug"), deadline_passed=False) == "dependency_error"


def test_error_in_our_own_code_is_located_where_it_was_raised() -> None:
    with pytest.raises(ValueError) as raised:
        security_filter(())

    location = error_location(raised.value)

    assert re.fullmatch(r"security_filter\.py:\d+ in security_filter", location)


def test_error_in_a_library_is_located_at_the_line_of_ours_that_called_it(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError) as raised:
        read_application_config(tmp_path / "missing.yaml")

    location = error_location(raised.value)

    assert re.fullmatch(r"settings\.py:\d+ in read_application_config", location)


def test_error_outside_our_own_code_is_located_at_its_deepest_frame() -> None:
    with pytest.raises(ZeroDivisionError) as raised:
        _ = 1 / 0

    location = error_location(raised.value)

    assert re.fullmatch(r"test_chat_service\.py:\d+ in test_error_outside_.*", location)


def test_error_that_was_never_raised_has_no_known_place() -> None:
    assert error_location(RuntimeError("never raised")) == "unknown place"


def test_answered_turn_streams_the_answer_and_closes_with_footer_and_source(
    make_settings: MakeSettings,
) -> None:
    settings = make_settings()
    fakes = Fakes()

    run_turn(settings, fakes)

    assert fakes.channel.statuses == [settings.user_texts.status]
    assert fakes.channel.deltas == ["De proeftijd duurt", " twee maanden [1]."]
    assert fakes.channel.finals == [
        FinalAnswer(
            text=settings.user_texts.footer,
            citations=(
                Citation(
                    number=1,
                    title="CAO",
                    section="2.5 Proeftijd",
                    page=None,
                    content="De proeftijd duurt twee maanden.",
                    url=f"https://links.example/abc1234/cao/cao.docx?{FakeSourceLinkProvider.READ_LINK_MARKER}",
                ),
            ),
            follow_up_questions=(),
            outcome="answered",
            outcome_reason=None,
            replaces_streamed_text=False,
        )
    ]


def test_answered_turn_writes_the_complete_audit_event(make_settings: MakeSettings) -> None:
    settings = make_settings()
    fakes = Fakes()

    run_turn(settings, fakes)

    assert only_event(fakes) == AuditEvent(
        timestamp=START,
        request_id="id-1",
        conversation_id="id-2",
        turn_id="id-3",
        channel="teams_personal",
        user_ref=PRINCIPAL.object_id,
        question=QUESTION,
        answer=ANSWER,
        outcome="answered",
        outcome_reason=None,
        content_filter_category=None,
        channel_message_id="fake-message-1",
        sources=(
            AuditSource(number=1, chunk_id="cao-19", source_id="cao", score=0.03, cited=True),
            AuditSource(number=2, chunk_id="verlof-4", source_id="verlof", score=0.02, cited=False),
        ),
        entitlements=("all-employees",),
        citations=CitationCounts(valid=1, invalid=0, coverage=1.0),
        versions=Versions(
            image=None,
            prompt=prompt_version(settings.grounded_prompt),
            model_deployment="chat-made-up",
            index_name="made-up-index",
            corpus_commit="abc1234",
        ),
        # The fake clock moves 100 ms with every reading; the generation holds two readings.
        timings=Timings(
            authorization_ms=100,
            retrieval_ms=100,
            first_token_ms=100,
            generation_ms=200,
            delivery_ms=100,
            total_ms=1000,
        ),
        tokens=TOKENS,
    )


def test_turn_returns_its_turn_id(make_settings: MakeSettings) -> None:
    fakes = Fakes()

    turn_id = run_turn(make_settings(), fakes)

    assert turn_id == only_event(fakes).turn_id == "id-3"


def test_conversation_id_of_the_channel_is_recorded(make_settings: MakeSettings) -> None:
    fakes = Fakes()

    run_turn(make_settings(), fakes, conversation_id="teams-conversation-7")

    assert only_event(fakes).conversation_id == "teams-conversation-7"


def test_refused_sender_gets_no_status_and_nothing_is_searched(make_settings: MakeSettings) -> None:
    settings = make_settings()
    fakes = Fakes(authorization=FakeAuthorizationService(AccessDenied("not_on_allowlist")))

    run_turn(settings, fakes)

    assert only_final(fakes).text == settings.user_texts.unauthorized
    assert (fakes.channel.statuses, fakes.retriever.searches) == ([], [])
    assert only_event(fakes).entitlements == ()


def test_refused_message_gets_no_status_and_nothing_is_searched(
    make_settings: MakeSettings,
) -> None:
    settings = make_settings()
    fakes = Fakes()

    run_turn(settings, fakes, question="   ")

    assert only_final(fakes).text == settings.user_texts.blocked_no_text
    assert (fakes.channel.statuses, fakes.retriever.searches) == ([], [])


def test_step_the_turn_did_not_reach_has_no_timing(make_settings: MakeSettings) -> None:
    fakes = Fakes()

    run_turn(make_settings(), fakes, question="")

    timings = only_event(fakes).timings
    assert (timings.authorization_ms, timings.delivery_ms) == (100, 100)
    assert (timings.retrieval_ms, timings.first_token_ms, timings.generation_ms) == (None,) * 3


def test_search_gets_the_question_and_the_entitlements_of_the_access(
    make_settings: MakeSettings,
) -> None:
    fakes = Fakes()

    run_turn(make_settings(), fakes)

    assert fakes.retriever.searches == [(QUESTION, ("all-employees",))]


def test_model_gets_only_the_selected_hits(make_settings: MakeSettings) -> None:
    fakes = Fakes()

    run_turn(make_settings(top_k=1), fakes)

    [prompt] = fakes.generator.prompts
    assert "[1] CAO" in prompt.message and "[2]" not in prompt.message
    assert [source.chunk_id for source in only_event(fakes).sources] == ["cao-19"]


def test_failed_search_gives_error_after_the_status_update(make_settings: MakeSettings) -> None:
    settings = make_settings()
    fakes = Fakes(retriever=FakeRetriever(fails=True))

    run_turn(settings, fakes)

    assert fakes.channel.statuses == [settings.user_texts.status]
    assert only_final(fakes).text == settings.user_texts.error
    assert only_event(fakes).outcome_reason == "dependency_error"
    assert fakes.generator.prompts == []


def test_sentinel_is_never_streamed(make_settings: MakeSettings) -> None:
    settings = make_settings()
    fakes = Fakes(generator=FakeGenerator(model_call("[[ONVOL", "DOENDE]]", " Zie [1].")))

    run_turn(settings, fakes)

    final = only_final(fakes)
    assert fakes.channel.deltas == []
    assert (final.text, final.replaces_streamed_text) == (
        settings.user_texts.insufficient_information,
        False,
    )
    assert (only_event(fakes).answer, only_event(fakes).citations) == (
        "[[ONVOLDOENDE]] Zie [1].",
        None,
    )


def test_start_of_an_answer_is_held_back_until_it_is_no_sentinel(
    make_settings: MakeSettings,
) -> None:
    fakes = Fakes(generator=FakeGenerator(model_call("[", "1] Twee maanden.", " Zie de cao.")))

    run_turn(make_settings(), fakes)

    assert fakes.channel.deltas == ["[1] Twee maanden.", " Zie de cao."]
    assert only_event(fakes).outcome == "answered"


def test_answer_without_valid_citation_is_replaced_by_the_not_grounded_notice(
    make_settings: MakeSettings,
) -> None:
    settings = make_settings()
    fakes = Fakes(generator=FakeGenerator(model_call("De proeftijd duurt twee maanden [7].")))

    run_turn(settings, fakes)

    assert only_final(fakes) == FinalAnswer(
        text=settings.user_texts.not_grounded,
        citations=(),
        follow_up_questions=(),
        outcome="insufficient_information",
        outcome_reason="no_valid_citation",
        replaces_streamed_text=True,
    )
    assert only_event(fakes).citations == CitationCounts(valid=0, invalid=1, coverage=0.0)
    assert fakes.source_links.chunks == []


def test_cut_off_answer_is_replaced_and_its_citations_are_not_checked(
    make_settings: MakeSettings,
) -> None:
    fakes = Fakes(generator=FakeGenerator(model_call("Twee maanden [1].", status="output_limit")))

    run_turn(make_settings(), fakes)

    event = only_event(fakes)
    assert only_final(fakes).replaces_streamed_text is True
    assert (event.answer, event.citations, event.tokens) == ("Twee maanden [1].", None, TOKENS)
    assert [source.cited for source in event.sources] == [False, False]


def test_failed_model_call_keeps_the_streamed_text_in_the_audit_event(
    make_settings: MakeSettings,
) -> None:
    settings = make_settings()
    fakes = Fakes(generator=FakeGenerator(model_call("De proeftijd ", "duurt"), fails_after=1))

    run_turn(settings, fakes)

    final, event = only_final(fakes), only_event(fakes)
    assert (final.text, final.replaces_streamed_text) == (settings.user_texts.error, True)
    assert (event.outcome_reason, event.answer) == ("dependency_error", "De proeftijd ")
    assert (event.timings.first_token_ms, event.timings.generation_ms) == (100, None)
    assert event.tokens is None


def test_stream_without_end_event_gives_error(make_settings: MakeSettings) -> None:
    fakes = Fakes(generator=FakeGenerator(model_call("Twee maanden [1].")[:1]))

    run_turn(make_settings(), fakes)

    assert only_event(fakes).outcome_reason == "dependency_error"


def test_failed_source_link_gives_error_instead_of_an_answer_without_link(
    make_settings: MakeSettings,
) -> None:
    settings = make_settings()
    fakes = Fakes(source_links=FakeSourceLinkProvider(fails=True))

    run_turn(settings, fakes)

    assert only_final(fakes) == FinalAnswer(
        text=settings.user_texts.error,
        citations=(),
        follow_up_questions=(),
        outcome="error",
        outcome_reason="dependency_error",
        replaces_streamed_text=True,
    )
    assert fakes.source_links.chunks == [CAO]


def test_fault_of_our_own_gives_error_and_logs_only_the_type_of_the_error(
    make_settings: MakeSettings, caplog: pytest.LogCaptureFixture
) -> None:
    fakes = Fakes(retriever=BrokenRetriever(hits=HITS))

    with caplog.at_level(logging.ERROR):
        run_turn(make_settings(), fakes)

    assert only_event(fakes).outcome_reason == "dependency_error"
    [message] = caplog.messages
    assert re.fullmatch(
        r"turn id-3 failed: dependency_error \(RuntimeError at chat_service\.py:\d+ in _search\)",
        message,
    )
    assert QUESTION not in caplog.text


def test_failed_status_update_stops_the_turn_before_the_search(make_settings: MakeSettings) -> None:
    fakes = Fakes(channel=FakeResponseChannel(fails_on=frozenset({"send_status"})))

    run_turn(make_settings(), fakes)

    event = only_event(fakes)
    assert fakes.retriever.searches == []
    assert (event.outcome, event.outcome_reason) == ("error", "delivery_error")
    assert event.channel_message_id == "fake-message-1"


def test_failed_delta_stops_the_turn_and_counts_as_streamed(make_settings: MakeSettings) -> None:
    fakes = Fakes(channel=FakeResponseChannel(fails_on=frozenset({"send_delta"})))

    run_turn(make_settings(), fakes)

    assert only_final(fakes).replaces_streamed_text is True
    assert only_event(fakes).outcome_reason == "delivery_error"


def test_failed_delta_closes_the_model_stream_before_the_final_message(
    make_settings: MakeSettings,
) -> None:
    generator = FakeGenerator(ANSWER_CALL)
    channel = StreamWatchingChannel(generator)

    run_turn(make_settings(), Fakes(generator=generator, channel=channel))

    assert channel.stream_closed_at_final is True


def test_fault_of_the_channel_in_the_status_update_is_a_delivery_error(
    make_settings: MakeSettings,
) -> None:
    fakes = Fakes(channel=FakeResponseChannel(breaks_on=frozenset({"send_status"})))

    run_turn(make_settings(), fakes)

    assert fakes.retriever.searches == []
    assert only_event(fakes).outcome_reason == "delivery_error"


def test_fault_of_the_channel_in_answer_text_is_a_delivery_error_logged_by_its_own_type(
    make_settings: MakeSettings, caplog: pytest.LogCaptureFixture
) -> None:
    fakes = Fakes(channel=FakeResponseChannel(breaks_on=frozenset({"send_delta"})))

    with caplog.at_level(logging.ERROR):
        run_turn(make_settings(), fakes)

    [message] = caplog.messages
    assert only_event(fakes).outcome_reason == "delivery_error"
    assert re.fullmatch(
        r"turn id-3 failed: delivery_error \(RuntimeError at chat_service\.py:\d+ in \w+\)", message
    )


def test_failed_final_message_is_recorded_as_delivery_error_without_second_attempt(
    make_settings: MakeSettings,
) -> None:
    fakes = Fakes(channel=FakeResponseChannel(fails_on=frozenset({"send_final"})))

    run_turn(make_settings(), fakes)

    event = only_event(fakes)
    assert only_final(fakes).outcome == "answered"
    assert (event.outcome, event.outcome_reason) == ("error", "delivery_error")
    assert (event.channel_message_id, event.timings.delivery_ms) == (None, None)
    assert (event.answer, event.citations) == (
        ANSWER,
        CitationCounts(valid=1, invalid=0, coverage=1.0),
    )


def test_fault_of_the_channel_in_the_final_message_still_gives_the_audit_event(
    make_settings: MakeSettings,
) -> None:
    fakes = Fakes(channel=FakeResponseChannel(breaks_on=frozenset({"send_final"})))

    run_turn(make_settings(), fakes)

    assert len(fakes.channel.final_attempts) == 1
    assert only_event(fakes).outcome_reason == "delivery_error"


def test_time_limit_in_the_stream_replaces_the_streamed_text(make_settings: MakeSettings) -> None:
    settings = make_settings(turn_timeout_seconds=1)
    fakes = Fakes(generator=FakeGenerator(model_call("De proeftijd ", "duurt"), hangs_after=1))

    run_turn(settings, fakes)

    final, event = only_final(fakes), only_event(fakes)
    assert (final.text, final.replaces_streamed_text) == (settings.user_texts.error, True)
    assert (event.outcome_reason, event.answer) == ("timeout", "De proeftijd ")


def test_held_back_end_that_does_not_become_the_marker_is_sent_after_all(
    make_settings: MakeSettings,
) -> None:
    fakes = Fakes(generator=FakeGenerator(model_call("Twee maanden [1]. Zie [[", "VERV ")))

    run_turn(make_settings(), fakes)

    assert fakes.channel.deltas == ["Twee maanden [1]. Zie", " [[VERV"]
    assert only_event(fakes).outcome == "answered"


def test_answered_turn_closes_with_the_follow_up_questions_of_the_block(
    make_settings: MakeSettings,
) -> None:
    block = "\n\n[[VERVOLGVRAGEN]]\n- Wanneer eindigt de proeftijd?\n- Kan hij langer duren?"
    fakes = Fakes(generator=FakeGenerator(model_call(ANSWER, block)))

    run_turn(make_settings(max_follow_up_questions=1), fakes)

    assert fakes.channel.deltas == [ANSWER]
    assert only_final(fakes).follow_up_questions == ("Wanneer eindigt de proeftijd?",)


def test_number_that_stands_only_in_the_block_gives_no_valid_citation(
    make_settings: MakeSettings,
) -> None:
    block = "\n[[VERVOLGVRAGEN]]\nGeldt artikel [1] ook voor mij?"
    fakes = Fakes(generator=FakeGenerator(model_call("De proeftijd duurt twee maanden.", block)))

    run_turn(make_settings(), fakes)

    event = only_event(fakes)
    assert (event.outcome, event.outcome_reason) == (
        "insufficient_information",
        "no_valid_citation",
    )
    assert only_final(fakes).follow_up_questions == ()


def test_block_counts_for_neither_the_citations_nor_the_coverage(
    make_settings: MakeSettings,
) -> None:
    block = "\n[[VERVOLGVRAGEN]]\nGeldt [7] dat ook?\nEn [2]?"
    fakes = Fakes(generator=FakeGenerator(model_call("Twee maanden [1]. Daarna vast.", block)))

    run_turn(make_settings(), fakes)

    assert only_event(fakes).citations == CitationCounts(valid=1, invalid=0, coverage=0.5)


def test_audit_event_answer_holds_the_block(make_settings: MakeSettings) -> None:
    block = "\n\n[[VERVOLGVRAGEN]]\nWanneer eindigt de proeftijd?"
    fakes = Fakes(generator=FakeGenerator(model_call(ANSWER, block)))

    run_turn(make_settings(), fakes)

    assert only_event(fakes).answer == ANSWER + block

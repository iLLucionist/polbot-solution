from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from tests.fakes.audit_sink import FakeAuditSink

from polbot.audit.blob_sink import BlobAuditSink
from polbot.audit.local_file_sink import LocalFileAuditSink
from polbot.azure_clients import create_clients
from polbot.conversation.memory_store import MemoryConversationStore
from polbot.generation.model_adapter import ResponsesGenerator
from polbot.generation.rewrite import REWRITE_FORMAT
from polbot.main import (
    build_audit_sink,
    build_chat_service,
    build_conversation_store,
    create_app,
    new_id,
    now,
)
from polbot.settings import Settings

MakeSettings = Callable[..., Settings]

# Not on the allowlist of the made-up settings, so a turn ends before any Azure call.
OTHER_USER = "00000000-0000-0000-0000-0000000000ff"


def post_chat(settings: Settings, audit: FakeAuditSink) -> int:
    app = create_app(settings, create_clients(settings), audit)

    with TestClient(app) as client:
        response = client.post("/v1/chat", json={"question": "Hoe lang duurt de proeftijd?"})
    return response.status_code


def test_chat_route_is_absent_when_http_chat_mode_is_off(make_settings: MakeSettings) -> None:
    audit = FakeAuditSink()

    status = post_chat(make_settings(http_chat_mode="off"), audit)

    assert status == 404
    assert audit.events == []


def test_dev_mode_runs_a_turn_on_chat_service_as_the_builder(make_settings: MakeSettings) -> None:
    audit = FakeAuditSink()
    settings = make_settings(http_chat_mode="dev", builder_object_id=OTHER_USER)

    status = post_chat(settings, audit)

    assert status == 200
    [event] = audit.events
    assert (event.user_ref, event.channel) == (OTHER_USER, "http")
    assert (event.outcome, event.outcome_reason) == ("unauthorized", "not_on_allowlist")


def test_dev_mode_without_builder_object_id_refuses_start(make_settings: MakeSettings) -> None:
    settings = make_settings(http_chat_mode="dev", builder_object_id=None)

    with pytest.raises(ValueError, match="needs builderObjectId"):
        create_app(settings, create_clients(settings), FakeAuditSink())


def test_container_app_writes_audit_lines_to_blob(make_settings: MakeSettings) -> None:
    settings = make_settings(
        container_app_name="ca-made-up", container_app_replica_name="ca-made-up--rev1-abc"
    )

    sink = build_audit_sink(settings, create_clients(settings))

    assert isinstance(sink, BlobAuditSink)
    assert sink.replica == "ca-made-up--rev1-abc"


def test_outside_container_app_audit_lines_go_to_the_local_file(
    make_settings: MakeSettings,
) -> None:
    settings = make_settings()

    sink = build_audit_sink(settings, create_clients(settings))

    assert isinstance(sink, LocalFileAuditSink)


def test_container_app_without_replica_name_refuses_start(make_settings: MakeSettings) -> None:
    settings = make_settings(container_app_name="ca-made-up")

    with pytest.raises(ValueError, match="CONTAINER_APP_REPLICA_NAME"):
        build_audit_sink(settings, create_clients(settings))


def test_settings_read_the_replica_name_from_the_environment(
    make_settings: MakeSettings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CONTAINER_APP_REPLICA_NAME", "ca-made-up--rev1-abc")

    settings = make_settings()

    assert settings.container_app_replica_name == "ca-made-up--rev1-abc"


def test_clock_gives_the_time_with_a_time_zone() -> None:
    assert now().tzinfo is not None


def test_ids_are_new_on_every_call() -> None:
    assert new_id() != new_id()


def test_conversation_state_off_builds_no_conversation_store(make_settings: MakeSettings) -> None:
    assert build_conversation_store(make_settings(conversation_state="off")) is None


def test_conversation_state_memory_builds_the_memory_store(make_settings: MakeSettings) -> None:
    store = build_conversation_store(make_settings(conversation_state="memory"))

    assert isinstance(store, MemoryConversationStore)


def test_chat_service_gets_the_rewrite_call_with_its_own_deployment_effort_and_format(
    make_settings: MakeSettings,
) -> None:
    settings = make_settings(rewrite_deployment_name="rewrite-made-up")

    service = build_chat_service(settings, create_clients(settings), FakeAuditSink())

    rewriter, generator = service.rewriter, service.generator
    assert isinstance(rewriter, ResponsesGenerator)
    assert isinstance(generator, ResponsesGenerator)
    assert (rewriter.deployment, rewriter.reasoning_effort) == ("rewrite-made-up", "low")
    assert rewriter.text_format == REWRITE_FORMAT
    assert (generator.deployment, generator.text_format) == ("chat-made-up", None)


@pytest.mark.parametrize(
    ("conversation_state", "store_type"),
    [("off", type(None)), ("memory", MemoryConversationStore)],
)
def test_chat_service_gets_the_store_that_conversation_state_names(
    make_settings: MakeSettings, conversation_state: str, store_type: type
) -> None:
    settings = make_settings(conversation_state=conversation_state)

    service = build_chat_service(settings, create_clients(settings), FakeAuditSink())

    assert type(service.conversations) is store_type

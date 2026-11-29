from collections.abc import Callable
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from tests.chat_turn import ANSWER, CAO, Fakes, counted_ids, model_call, ticking_clock
from tests.fakes.authorization_service import FakeAuthorizationService
from tests.fakes.generator import FakeGenerator

from polbot.api.chat import create_chat_router, dev_principal
from polbot.auth.access import AccessDenied
from polbot.auth.principal import Principal
from polbot.services.chat_service import ChatService
from polbot.settings import Settings

MakeSettings = Callable[..., Settings]

BUILDER = "00000000-0000-0000-0000-00000000000c"
DEV_PRINCIPAL = Principal(
    tenant_id="00000000-0000-0000-0000-00000000000b",
    object_id=BUILDER,
    auth_source="entra_token",
    channel="http",
)


def ask(settings: Settings, fakes: Fakes, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    service = ChatService(
        settings,
        fakes.authorization,
        fakes.retriever,
        fakes.generator,
        rewriter=fakes.rewriter,
        conversations=fakes.conversations,
        source_links=fakes.source_links,
        audit=fakes.audit,
        now=ticking_clock(),
        new_id=counted_ids(),
    )
    api = FastAPI()
    api.include_router(create_chat_router(service, DEV_PRINCIPAL, lambda: "message-1"))

    with TestClient(api) as client:
        response = client.post("/v1/chat", json=body)
    return response.status_code, response.json()


@pytest.fixture
def http_settings(make_settings: MakeSettings) -> Settings:
    return make_settings(allowed_channels=("teams_personal", "http"))


def test_answered_turn_returns_answer_with_footer_and_its_source(http_settings: Settings) -> None:
    status, body = ask(http_settings, Fakes(), {"question": "Hoe lang duurt de proeftijd?"})

    assert status == 200
    assert body["answer"] == f"{ANSWER}\n\n{http_settings.user_texts.footer}"
    assert [citation["title"] for citation in body["citations"]] == [CAO.title]
    assert (body["outcome"], body["outcome_reason"]) == ("answered", None)


def test_answered_turn_returns_the_follow_up_questions_without_the_block(
    http_settings: Settings,
) -> None:
    block = "\n\n[[VERVOLGVRAGEN]]\nWanneer eindigt de proeftijd?"
    fakes = Fakes(generator=FakeGenerator(model_call(ANSWER, block)))

    _, body = ask(http_settings, fakes, {"question": "Hoe lang duurt de proeftijd?"})

    assert body["follow_up_questions"] == ["Wanneer eindigt de proeftijd?"]
    assert body["answer"] == f"{ANSWER}\n\n{http_settings.user_texts.footer}"


def test_turn_id_is_what_chat_service_returns(http_settings: Settings) -> None:
    fakes = Fakes()

    _, body = ask(http_settings, fakes, {"question": "Hoe lang duurt de proeftijd?"})

    assert body["turn_id"] == fakes.audit.events[0].turn_id


def test_refused_turn_returns_200_with_outcome_and_reason(http_settings: Settings) -> None:
    fakes = Fakes(authorization=FakeAuthorizationService(AccessDenied("not_on_allowlist")))

    status, body = ask(http_settings, fakes, {"question": "Hoe lang duurt de proeftijd?"})

    assert status == 200
    assert (body["outcome"], body["outcome_reason"]) == ("unauthorized", "not_on_allowlist")
    assert body["answer"] == http_settings.user_texts.unauthorized


def test_empty_question_returns_200_with_blocked(http_settings: Settings) -> None:
    status, body = ask(http_settings, Fakes(), {"question": ""})

    assert status == 200
    assert (body["outcome"], body["outcome_reason"]) == ("blocked", "no_text")


def test_every_question_is_asked_as_the_given_principal(http_settings: Settings) -> None:
    fakes = Fakes()

    ask(http_settings, fakes, {"question": "Hoe lang duurt de proeftijd?"})

    assert fakes.authorization.principals == [DEV_PRINCIPAL]


def test_conversation_id_of_the_request_reaches_the_audit_event(http_settings: Settings) -> None:
    fakes = Fakes()

    ask(
        http_settings, fakes, {"question": "Hoe lang duurt de proeftijd?", "conversation_id": "c-1"}
    )

    assert fakes.audit.events[0].conversation_id == "c-1"


def test_message_id_of_the_answer_reaches_the_audit_event(http_settings: Settings) -> None:
    fakes = Fakes()

    ask(http_settings, fakes, {"question": "Hoe lang duurt de proeftijd?"})

    assert fakes.audit.events[0].channel_message_id == "message-1"


def test_request_with_an_unknown_field_is_rejected(http_settings: Settings) -> None:
    fakes = Fakes()

    status, _ = ask(http_settings, fakes, {"question": "Hoe lang?", "entitlements": ["all"]})

    assert status == 422
    assert fakes.audit.events == []


def test_dev_principal_is_the_builder_in_the_configured_tenant_on_http(
    make_settings: MakeSettings,
) -> None:
    principal = dev_principal(make_settings(builder_object_id=BUILDER))

    assert principal == DEV_PRINCIPAL


def test_dev_principal_without_builder_object_id_is_refused(make_settings: MakeSettings) -> None:
    with pytest.raises(ValueError, match="httpChatMode=dev needs builderObjectId"):
        dev_principal(make_settings(builder_object_id=None))

import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from polbot.settings import Settings, load_settings, log_allowlist_size

CONFIG_FILE = Path("config/application.yaml")
PROMPTS_FOLDER = Path("prompts")
OBJECT_ID = "00000000-0000-0000-0000-00000000000c"

# An outputs file as the deploy scripts write it, with made-up values (design §12.2).
OUTPUTS: dict[str, dict[str, Any]] = {
    "environment": {
        "tenantId": "00000000-0000-0000-0000-00000000000b",
        "builderObjectId": OBJECT_ID,
        "allowedUserObjectIds": [OBJECT_ID],
        "searchIndexName": "made-up-index",
    },
    "foundation": {
        "chatDeploymentName": "chat-made-up",
        "embeddingDeploymentName": "embed-made-up",
        "foundryEndpoint": "https://aif-made-up.openai.azure.com/",
        "orchestratorIdentityClientId": "00000000-0000-0000-0000-00000000000d",
        "searchEndpoint": "https://srch-made-up.search.windows.net",
        "storageBlobEndpoint": "https://stmadeup.blob.core.windows.net/",
        "registryName": "crmadeup",
    },
    "app": {"fqdn": "ca-made-up.example"},
}


def write_outputs(folder: Path, outputs: dict[str, dict[str, Any]]) -> Path:
    path = folder / "outputs.sandbox.json"
    path.write_text(json.dumps(outputs), encoding="utf-8")
    return folder


def outputs_without_allowlist() -> dict[str, dict[str, Any]]:
    environment = {k: v for k, v in OUTPUTS["environment"].items() if k != "allowedUserObjectIds"}
    return OUTPUTS | {"environment": environment}


def test_settings_combine_application_yaml_and_every_outputs_section(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "sandbox")

    settings = load_settings(CONFIG_FILE, PROMPTS_FOLDER, write_outputs(tmp_path, OUTPUTS))

    assert settings.http_chat_mode == "off"
    assert settings.top_k == 8
    assert settings.user_texts.status
    assert settings.allowed_user_object_ids == (OBJECT_ID,)
    assert settings.search_endpoint == "https://srch-made-up.search.windows.net"
    assert settings.storage_blob_endpoint == "https://stmadeup.blob.core.windows.net/"


def test_environment_variables_override_application_yaml(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "sandbox")
    monkeypatch.setenv("HTTP_CHAT_MODE", "dev")
    monkeypatch.setenv("ALLOWED_CHANNELS", '["teams_personal", "http"]')

    settings = load_settings(CONFIG_FILE, PROMPTS_FOLDER, write_outputs(tmp_path, OUTPUTS))

    assert settings.http_chat_mode == "dev"
    assert settings.allowed_channels == ("teams_personal", "http")


def test_environment_variable_overrides_outputs_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "sandbox")
    monkeypatch.setenv("BUILDER_OBJECT_ID", "00000000-0000-0000-0000-0000000000ff")

    settings = load_settings(CONFIG_FILE, PROMPTS_FOLDER, write_outputs(tmp_path, OUTPUTS))

    assert settings.builder_object_id == "00000000-0000-0000-0000-0000000000ff"


def test_without_environment_no_outputs_file_is_read(tmp_path: Path) -> None:
    folder = write_outputs(tmp_path, OUTPUTS)

    with pytest.raises(ValidationError, match="search_endpoint"):
        load_settings(CONFIG_FILE, PROMPTS_FOLDER, folder)


def test_missing_allowlist_refuses_start(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ENVIRONMENT", "sandbox")
    folder = write_outputs(tmp_path, outputs_without_allowlist())

    with pytest.raises(ValidationError, match="allowed_user_object_ids"):
        load_settings(CONFIG_FILE, PROMPTS_FOLDER, folder)


def test_empty_allowlist_is_accepted(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ENVIRONMENT", "sandbox")
    monkeypatch.setenv("ALLOWED_USER_OBJECT_IDS", "[]")

    settings = load_settings(CONFIG_FILE, PROMPTS_FOLDER, write_outputs(tmp_path, OUTPUTS))

    assert settings.allowed_user_object_ids == ()


def test_empty_allowlist_logs_a_warning(
    make_settings: Callable[..., Settings], caplog: pytest.LogCaptureFixture
) -> None:
    settings = make_settings(allowed_user_object_ids=())

    log_allowlist_size(settings)

    assert [(r.levelno, r.getMessage()) for r in caplog.records] == [
        (logging.WARNING, "allowlist is empty: every user in the tenant may ask")
    ]


def test_allowlist_size_is_logged_without_the_ids(
    make_settings: Callable[..., Settings], caplog: pytest.LogCaptureFixture
) -> None:
    settings = make_settings(
        allowed_user_object_ids=(OBJECT_ID, "00000000-0000-0000-0000-0000000000ee")
    )
    caplog.set_level(logging.INFO)

    log_allowlist_size(settings)

    assert [(r.levelno, r.getMessage()) for r in caplog.records] == [
        (logging.INFO, "allowlist holds 2 object IDs")
    ]


def test_dev_chat_mode_is_accepted_outside_container_app(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(http_chat_mode="dev")

    assert settings.http_chat_mode == "dev"


def test_chat_mode_entra_is_refused_until_m1(make_settings: Callable[..., Settings]) -> None:
    with pytest.raises(ValidationError, match="http_chat_mode"):
        make_settings(http_chat_mode="entra")


def test_reasoning_effort_is_none_when_not_configured(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(reasoning_effort=None)

    assert settings.reasoning_effort is None


def test_unknown_reasoning_effort_refuses_start(make_settings: Callable[..., Settings]) -> None:
    with pytest.raises(ValidationError, match="reasoning_effort"):
        make_settings(reasoning_effort="laag")


def test_missing_user_text_refuses_start(make_settings: Callable[..., Settings]) -> None:
    with pytest.raises(ValidationError, match="footer"):
        make_settings(user_texts={"status": "Ik zoek…"})


def test_empty_identity_client_id_refuses_start(make_settings: Callable[..., Settings]) -> None:
    with pytest.raises(ValidationError):
        make_settings(orchestrator_identity_client_id="")


def test_refused_allowlist_does_not_show_its_value(make_settings: Callable[..., Settings]) -> None:
    with pytest.raises(ValidationError) as refusal:
        make_settings(allowed_user_object_ids=OBJECT_ID)

    assert "allowed_user_object_ids" in str(refusal.value)
    assert OBJECT_ID not in str(refusal.value)


def test_settings_read_the_grounded_prompt(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ENVIRONMENT", "sandbox")

    settings = load_settings(CONFIG_FILE, PROMPTS_FOLDER, write_outputs(tmp_path, OUTPUTS))

    assert settings.grounded_prompt == (PROMPTS_FOLDER / "grounded-answer.md").read_text(
        encoding="utf-8"
    )


def test_settings_read_the_conversation_instructions(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "sandbox")

    settings = load_settings(CONFIG_FILE, PROMPTS_FOLDER, write_outputs(tmp_path, OUTPUTS))

    assert settings.conversation_prompt == (PROMPTS_FOLDER / "conversation-context.md").read_text(
        encoding="utf-8"
    )


def test_settings_read_the_rewrite_prompt(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ENVIRONMENT", "sandbox")

    settings = load_settings(CONFIG_FILE, PROMPTS_FOLDER, write_outputs(tmp_path, OUTPUTS))

    assert settings.rewrite_prompt == (PROMPTS_FOLDER / "rewrite-question.md").read_text(
        encoding="utf-8"
    )


def test_empty_prompt_file_refuses_start(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ENVIRONMENT", "sandbox")
    prompts = tmp_path / "prompts"
    prompts.mkdir()
    (prompts / "grounded-answer.md").write_text("", encoding="utf-8")
    (prompts / "conversation-context.md").write_text("Een gesprek.", encoding="utf-8")
    (prompts / "rewrite-question.md").write_text("Herschrijf.", encoding="utf-8")

    with pytest.raises(ValidationError, match="grounded_prompt"):
        load_settings(CONFIG_FILE, prompts, write_outputs(tmp_path, OUTPUTS))


def test_rewrite_deployment_falls_back_to_the_chat_deployment(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings()

    assert settings.rewrite_deployment == "chat-made-up"


def test_rewrite_deployment_name_overrides_the_chat_deployment(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(rewrite_deployment_name="rewrite-made-up")

    assert settings.rewrite_deployment == "rewrite-made-up"


def test_settings_read_the_rewrite_reasoning_effort_from_application_yaml(
    make_settings: Callable[..., Settings],
) -> None:
    assert make_settings().rewrite_reasoning_effort == "low"


def test_missing_rewrite_reasoning_effort_refuses_start(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "sandbox")
    config = CONFIG_FILE.read_text(encoding="utf-8")
    config_file = tmp_path / "application.yaml"
    config_file.write_text(config.replace("rewriteReasoningEffort: low\n", ""), encoding="utf-8")

    with pytest.raises(ValidationError, match="rewrite_reasoning_effort"):
        load_settings(config_file, PROMPTS_FOLDER, write_outputs(tmp_path, OUTPUTS))


def test_settings_read_the_follow_up_limits(make_settings: Callable[..., Settings]) -> None:
    settings = make_settings()

    assert (settings.max_follow_up_questions, settings.max_follow_up_question_chars) == (3, 100)


def test_zero_follow_up_questions_is_accepted(make_settings: Callable[..., Settings]) -> None:
    settings = make_settings(max_follow_up_questions=0)

    assert settings.max_follow_up_questions == 0


def test_negative_number_of_follow_up_questions_refuses_start(
    make_settings: Callable[..., Settings],
) -> None:
    with pytest.raises(ValidationError, match="max_follow_up_questions"):
        make_settings(max_follow_up_questions=-1)


def test_follow_up_question_without_characters_refuses_start(
    make_settings: Callable[..., Settings],
) -> None:
    with pytest.raises(ValidationError, match="max_follow_up_question_chars"):
        make_settings(max_follow_up_question_chars=0)


def test_settings_read_turn_execution_from_application_yaml(
    make_settings: Callable[..., Settings],
) -> None:
    assert make_settings().turn_execution == "background"


def test_unknown_turn_execution_refuses_start(make_settings: Callable[..., Settings]) -> None:
    with pytest.raises(ValidationError, match="turn_execution"):
        make_settings(turn_execution="later")


def test_settings_read_the_log_level_from_application_yaml(
    make_settings: Callable[..., Settings],
) -> None:
    assert make_settings().log_level == "INFO"


def test_unknown_log_level_refuses_start(make_settings: Callable[..., Settings]) -> None:
    with pytest.raises(ValidationError, match="log_level"):
        make_settings(log_level="VERBOSE")


def test_settings_read_the_limit_on_the_final_message(
    make_settings: Callable[..., Settings],
) -> None:
    assert make_settings().final_message_timeout_seconds == 45


def test_limit_on_the_final_message_that_is_not_positive_refuses_start(
    make_settings: Callable[..., Settings],
) -> None:
    with pytest.raises(ValidationError, match="final_message_timeout_seconds"):
        make_settings(final_message_timeout_seconds=0)


def test_settings_read_the_conversation_session_from_application_yaml(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings()

    assert settings.conversation_state == "memory"
    assert settings.session_timeout_minutes == 15
    assert settings.conversation_state_turns == 6


def test_settings_read_the_line_about_a_new_conversation(
    make_settings: Callable[..., Settings],
) -> None:
    line = make_settings().user_texts.new_conversation

    assert line == (
        "We zijn een nieuw gesprek begonnen, omdat je 15 minuten niets hebt gevraagd."
        " Je eerdere vragen tellen niet meer mee."
    )


def test_settings_read_the_text_before_a_question_as_read(
    make_settings: Callable[..., Settings],
) -> None:
    text = make_settings().user_texts.question_as_read

    assert text == "Ik zoek op:"


def test_welcome_says_each_question_stands_alone_when_conversation_state_is_off(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(conversation_state="off")

    welcome = settings.welcome_text

    assert welcome == settings.user_texts.welcome
    assert "iedere vraag los" in welcome


def test_welcome_names_the_session_when_conversation_state_is_memory(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(conversation_state="memory")

    welcome = settings.welcome_text

    assert welcome == settings.user_texts.welcome_with_session
    assert "15 minuten" in welcome


def test_conversation_state_memory_is_accepted(make_settings: Callable[..., Settings]) -> None:
    settings = make_settings(conversation_state="memory")

    assert settings.conversation_state == "memory"


def test_unknown_conversation_state_refuses_start(make_settings: Callable[..., Settings]) -> None:
    with pytest.raises(ValidationError, match="conversation_state"):
        make_settings(conversation_state="table")


def test_timeout_of_zero_minutes_refuses_start(make_settings: Callable[..., Settings]) -> None:
    with pytest.raises(ValidationError, match="session_timeout_minutes"):
        make_settings(session_timeout_minutes=0)


def test_zero_session_turns_refuses_start(make_settings: Callable[..., Settings]) -> None:
    with pytest.raises(ValidationError, match="conversation_state_turns"):
        make_settings(conversation_state_turns=0)

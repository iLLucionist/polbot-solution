"""Shared fixtures: a clean environment for every test, valid settings and the app on request."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from tests.fakes.audit_sink import FakeAuditSink

from polbot.azure_clients import create_clients
from polbot.main import create_app
from polbot.settings import Settings, read_application_config

# The SDK loads a .env file into the environment on import (design §4.1), so clear
# everything it or our settings read before each test.
SDK_AND_AZURE_VARIABLES = [
    "CLIENT_ID",
    "CLIENT_SECRET",
    "TENANT_ID",
    "MANAGED_IDENTITY_CLIENT_ID",
    "DANGEROUSLY_ALLOW_UNAUTHENTICATED_REQUESTS",
    "CONTAINER_APP_NAME",
    "ENVIRONMENT",
]
SETTINGS_VARIABLES = [name.upper() for name in Settings.model_fields]

# Made-up values for what Bicep sets per environment, named as in the outputs file.
DEPLOYMENT_VALUES: dict[str, Any] = {
    "tenant_id": "00000000-0000-0000-0000-00000000000b",
    "allowed_user_object_ids": ("00000000-0000-0000-0000-00000000000c",),
    "search_endpoint": "https://srch-made-up.search.windows.net",
    "search_index_name": "made-up-index",
    "foundry_endpoint": "https://aif-made-up.openai.azure.com/",
    "chat_deployment_name": "chat-made-up",
    "embedding_deployment_name": "embed-made-up",
    "storage_blob_endpoint": "https://stmadeup.blob.core.windows.net/",
    "orchestrator_identity_client_id": "00000000-0000-0000-0000-00000000000d",
}


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove the SDK, Azure and settings variables from the environment of one test."""
    for name in SDK_AND_AZURE_VARIABLES + SETTINGS_VARIABLES:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def make_settings() -> Callable[..., Settings]:
    """Return a function that builds valid settings from the real application.yaml and prompts.

    Keyword arguments override single values, by field name.
    """
    application = read_application_config(Path("config/application.yaml"))
    prompt: dict[str, Any] = {
        "grounded_prompt": Path("prompts/grounded-answer.md").read_text(encoding="utf-8"),
        "conversation_prompt": Path("prompts/conversation-context.md").read_text(encoding="utf-8"),
        "rewrite_prompt": Path("prompts/rewrite-question.md").read_text(encoding="utf-8"),
    }

    def make(**overrides: Any) -> Settings:
        """Build the settings with the overrides applied."""
        return Settings(**(application | prompt | DEPLOYMENT_VALUES | overrides))

    return make


@pytest.fixture
def make_app() -> Callable[[Settings], FastAPI]:
    """Return a function that builds the app from settings, real Azure clients and a fake audit.

    Making the clients calls nothing in Azure; only a turn that gets past the checks would.
    """

    def make(settings: Settings) -> FastAPI:
        """Build the app on the settings."""
        return create_app(settings, create_clients(settings), FakeAuditSink())

    return make

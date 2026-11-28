"""Settings for the integration tests: the sandbox, read as the app reads it locally.

The async Azure clients belong to one event loop, so each test makes and closes its own
clients inside its own `asyncio.run`, with `run_with_clients`.
"""

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path

import pytest

from polbot.azure_clients import AzureClients, close_clients, create_clients
from polbot.settings import Settings, load_settings

# The environment whose outputs file the tests read; docs/NOTES.md names it.
ENVIRONMENT = "sandbox"


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Return the settings of the sandbox from application.yaml, the prompt and the outputs."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("ENVIRONMENT", ENVIRONMENT)
        return load_settings(
            Path("config/application.yaml"), Path("prompts/grounded-answer.md"), Path(".local")
        )


def run_with_clients[T](settings: Settings, use: Callable[[AzureClients], Awaitable[T]]) -> T:
    """Return what `use` returns, given fresh clients that are closed afterwards."""

    async def run() -> T:
        clients = create_clients(settings)
        try:
            return await use(clients)
        finally:
            await close_clients(clients)

    return asyncio.run(run())

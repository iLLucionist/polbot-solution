"""Shared fixtures: every test starts without the variables the Teams SDK and Azure read."""

import pytest

# The SDK loads a .env file into the environment on import (design §4.1), so clear
# everything it or our settings read before each test.
SDK_AND_AZURE_VARIABLES = [
    "CLIENT_ID",
    "CLIENT_SECRET",
    "TENANT_ID",
    "MANAGED_IDENTITY_CLIENT_ID",
    "DANGEROUSLY_ALLOW_UNAUTHENTICATED_REQUESTS",
    "CONTAINER_APP_NAME",
]


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove the SDK and Azure variables from the environment of one test."""
    for name in SDK_AND_AZURE_VARIABLES:
        monkeypatch.delenv(name, raising=False)

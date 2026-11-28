import asyncio
from collections.abc import Callable

from azure.identity.aio import DefaultAzureCredential, ManagedIdentityCredential

from polbot.azure_clients import close_clients, create_clients, create_credential
from polbot.settings import Settings


def test_credential_in_container_app_is_managed_identity(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(container_app_name="ca-made-up")

    credential = create_credential(settings)

    assert isinstance(credential, ManagedIdentityCredential)
    asyncio.run(credential.close())


def test_credential_outside_azure_is_default_chain(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings()

    credential = create_credential(settings)

    assert isinstance(credential, DefaultAzureCredential)
    asyncio.run(credential.close())


def test_model_client_uses_v1_api_of_foundry_endpoint(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings(foundry_endpoint="https://aif-made-up.openai.azure.com/")

    clients = create_clients(settings)

    assert str(clients.model.base_url) == "https://aif-made-up.openai.azure.com/openai/v1/"
    asyncio.run(close_clients(clients))

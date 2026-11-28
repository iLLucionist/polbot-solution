"""The credential and the Azure clients of the orchestrator: one of each per process (design §6).

The async clients of the Azure SDK use aiohttp, which they pick up on their own;
they must be closed at shutdown, or aiohttp warns about open sessions.
"""

from dataclasses import dataclass

from azure.core.credentials_async import AsyncTokenCredential
from azure.identity.aio import (
    DefaultAzureCredential,
    ManagedIdentityCredential,
    get_bearer_token_provider,
)
from azure.search.documents.aio import SearchClient
from azure.storage.blob.aio import BlobServiceClient
from openai import AsyncOpenAI

from polbot.settings import Settings

# The scope of the Entra token for the model; the corpus tool and the readiness check
# embed with it. The Findings of M0-C04 record which scope works for chat (design §5.3).
COGNITIVE_SERVICES_SCOPE = "https://cognitiveservices.azure.com/.default"


@dataclass(frozen=True)
class AzureClients:
    """The credential and the clients for Search, the model and Storage, shared by every turn."""

    credential: AsyncTokenCredential
    search: SearchClient
    model: AsyncOpenAI
    storage: BlobServiceClient


def create_credential(settings: Settings) -> AsyncTokenCredential:
    """Return the managed identity of the orchestrator in a Container App, else the default chain.

    The client ID comes from the settings, not from `MANAGED_IDENTITY_CLIENT_ID`, which
    belongs to the Teams SDK (design §4.1, §6 keuze 7). Without it a user-assigned identity
    gets no token. Locally the default chain finds the `az login`.
    """
    if settings.in_container_app:
        return ManagedIdentityCredential(client_id=settings.orchestrator_identity_client_id)
    return DefaultAzureCredential()


def create_clients(settings: Settings) -> AzureClients:
    """Return the credential and the clients, each with an Entra token and no key.

    The model client uses the v1 API of Azure OpenAI, which takes no `api-version`
    (design §5.3).
    """
    credential = create_credential(settings)
    search = SearchClient(settings.search_endpoint, settings.search_index_name, credential)
    model = AsyncOpenAI(
        base_url=f"{settings.foundry_endpoint.rstrip('/')}/openai/v1/",
        api_key=get_bearer_token_provider(credential, COGNITIVE_SERVICES_SCOPE),
    )
    storage = BlobServiceClient(settings.storage_blob_endpoint, credential=credential)
    return AzureClients(credential=credential, search=search, model=model, storage=storage)


async def close_clients(clients: AzureClients) -> None:
    """Close the clients, then the credential they share."""
    await clients.search.close()
    await clients.model.close()
    await clients.storage.close()
    await clients.credential.close()

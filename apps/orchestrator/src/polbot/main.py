"""Entry point of the orchestrator: builds the FastAPI app with ChatService and the Teams SDK."""

import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI
from microsoft_teams.apps import App

from polbot.api.chat import create_chat_router, dev_principal
from polbot.api.health import create_health_router
from polbot.audit.local_file_sink import LocalFileAuditSink
from polbot.audit.sink import AuditSink
from polbot.auth.authorization import StaticAuthorizationService
from polbot.auth.static_entitlement_resolver import StaticEntitlementResolver
from polbot.azure_clients import AzureClients, close_clients, create_clients
from polbot.channels.teams.adapter import (
    create_install_handler,
    create_message_handler,
    create_teams_app,
)
from polbot.channels.teams.guards import check_startup
from polbot.channels.teams.response_channel import TeamsResponseChannel
from polbot.channels.teams.seen_activities import REDELIVERY_WINDOW, SeenActivities
from polbot.channels.teams.turns import wait_for_turns
from polbot.generation.model_adapter import ResponsesGenerator
from polbot.retrieval.blob_source_links import BlobSourceLinkProvider
from polbot.retrieval.search_retriever import SearchRetriever, question_embedder
from polbot.services.chat_service import ChatService
from polbot.settings import Settings, load_settings, log_allowlist_size


def now() -> datetime:
    """Return the current time in UTC: the clock of every turn."""
    return datetime.now(UTC)


def new_id() -> str:
    """Return a new random UUID as text: the IDs of every turn."""
    return str(uuid4())


def build_chat_service(settings: Settings, clients: AzureClients, audit: AuditSink) -> ChatService:
    """Build `ChatService` on the adapters of units E1 to E3, with the clock and UUIDs."""
    embed = question_embedder(
        clients.model, settings.embedding_deployment_name, settings.embedding_dimensions
    )
    return ChatService(
        settings,
        authorization=StaticAuthorizationService(
            settings.tenant_id, settings.allowed_user_object_ids, StaticEntitlementResolver()
        ),
        retriever=SearchRetriever(clients.search, embed, settings.search_candidates),
        generator=ResponsesGenerator(
            clients.model,
            settings.chat_deployment_name,
            settings.max_output_tokens,
            settings.reasoning_effort,
        ),
        source_links=BlobSourceLinkProvider(clients.storage, settings.source_link_ttl_hours, now),
        audit=audit,
        now=now,
        new_id=new_id,
    )


def build_teams_app(
    api: FastAPI, settings: Settings, chat_service: ChatService, tasks: set[asyncio.Task[None]]
) -> App:
    """Build the Teams SDK app on `api`: a message starts a turn of `chat_service`.

    `tasks` holds the turns that run in the background; the app waits for them at shutdown.
    """
    on_message = create_message_handler(
        chat_service,
        TeamsResponseChannel,
        settings.turn_execution,
        SeenActivities(now, REDELIVERY_WINDOW),
        {},
        tasks,
    )
    on_install = create_install_handler(settings.user_texts.welcome)
    return create_teams_app(api, on_message, on_install)


def create_app(settings: Settings, clients: AzureClients, audit: AuditSink) -> FastAPI:
    """Build the FastAPI app with health routes, `/v1/chat` in dev mode and the Teams SDK.

    At shutdown the app waits for the running turns, then closes the clients.

    Raises:
        StartupRefusedError: In a Container App, when the SDK credentials or options are unsafe.
        ValueError: In dev mode, when `builderObjectId` is not set.
    """
    # Say once at startup how many users the allowlist admits (design §7.3).
    log_allowlist_size(settings)
    chat_service = build_chat_service(settings, clients, audit)
    tasks: set[asyncio.Task[None]] = set()

    # The lifespan initialises the SDK, which registers POST /api/messages; not
    # app.start(), which would start a second server (design §4.1). It uses
    # teams_app, built below: uvicorn runs the lifespan only after create_app returns.
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        """Initialise the Teams SDK before the app serves requests.

        After the last request the running turns end first, each with its final message
        and its audit line (design §6, keuze 10d); then the clients close.
        """
        await teams_app.initialize()
        yield
        await wait_for_turns(tasks)
        await close_clients(clients)

    # The FastAPI app with the health routes; /v1/chat only in dev mode, which the
    # settings refuse in a Container App (design §5.2).
    api = FastAPI(lifespan=lifespan)
    api.include_router(create_health_router())
    if settings.http_chat_mode == "dev":
        api.include_router(create_chat_router(chat_service, dev_principal(settings), new_id))

    # The Teams SDK on the same app; check what it resolved before the app serves anything.
    teams_app = build_teams_app(api, settings, chat_service, tasks)
    check_startup(teams_app, settings)
    return api


def create_app_from_environment() -> FastAPI:
    """Set up logging, read the settings and make the clients, then build the app.

    The factory uvicorn calls. The paths are relative to the working folder: the
    repository root locally, /app in the image, where the Dockerfile puts `config/` and
    `prompts/` at the same place. The audit file goes into `.local/`, which Git ignores.
    """
    logging.basicConfig(level=logging.INFO)
    settings = load_settings(
        Path("config/application.yaml"), Path("prompts/grounded-answer.md"), Path(".local")
    )
    audit = LocalFileAuditSink(Path(".local/audit.jsonl"))
    return create_app(settings, create_clients(settings), audit)

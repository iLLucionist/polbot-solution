"""Entry point of the orchestrator: builds the FastAPI app with the Teams SDK mounted."""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from polbot.api.health import create_health_router
from polbot.channels.teams.echo import create_teams_app
from polbot.channels.teams.guards import check_startup
from polbot.settings import Settings, load_settings, log_allowlist_size


def create_app(settings: Settings) -> FastAPI:
    """Build the FastAPI app with health routes and the Teams SDK; refuse an unsafe SDK set-up.

    Raises:
        StartupRefusedError: In a Container App, when the SDK credentials or options are unsafe.
    """
    # Say once at startup how many users the allowlist admits (design §7.3).
    log_allowlist_size(settings)

    # The lifespan initialises the SDK, which registers POST /api/messages; not
    # app.start(), which would start a second server (design §4.1). It uses
    # teams_app, built below: uvicorn runs the lifespan only after create_app returns.
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        """Initialise the Teams SDK before the app serves requests."""
        await teams_app.initialize()
        yield

    # The FastAPI app with the health routes and the Teams SDK on it.
    api = FastAPI(lifespan=lifespan)
    api.include_router(create_health_router())
    teams_app = create_teams_app(api)

    # Check what the SDK resolved before the app serves anything.
    check_startup(teams_app, settings)
    return api


def create_app_from_environment() -> FastAPI:
    """Set up logging and read the settings, then build the app; the factory uvicorn calls.

    The paths are relative to the working folder: the repository root locally, /app
    in the image, where the Dockerfile puts `config/` and `prompts/` at the same place.
    """
    logging.basicConfig(level=logging.INFO)
    settings = load_settings(
        Path("config/application.yaml"), Path("prompts/grounded-answer.md"), Path(".local")
    )
    return create_app(settings)

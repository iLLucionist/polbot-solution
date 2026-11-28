from collections.abc import Callable

import pytest
from fastapi import FastAPI
from microsoft_teams.apps import App, AppOptions

from polbot.channels.teams.guards import StartupRefusedError, check_startup
from polbot.settings import Settings

CONTAINER_APP_NAME = "any-container-app"
COMPLETE_CREDENTIALS = {
    "CLIENT_ID": "00000000-0000-0000-0000-00000000000a",
    "CLIENT_SECRET": "not-a-real-secret",
    "TENANT_ID": "00000000-0000-0000-0000-00000000000b",
}


def set_environment(monkeypatch: pytest.MonkeyPatch, variables: dict[str, str]) -> None:
    for name, value in variables.items():
        monkeypatch.setenv(name, value)


@pytest.mark.parametrize(
    ("variables", "options"),
    [
        ({"CLIENT_ID": COMPLETE_CREDENTIALS["CLIENT_ID"]}, AppOptions()),
        ({k: v for k, v in COMPLETE_CREDENTIALS.items() if k != "TENANT_ID"}, AppOptions()),
        ({k: v for k, v in COMPLETE_CREDENTIALS.items() if k != "CLIENT_SECRET"}, AppOptions()),
        ({}, AppOptions(client_id=COMPLETE_CREDENTIALS["CLIENT_ID"])),
        (
            {},
            AppOptions(
                client_id=COMPLETE_CREDENTIALS["CLIENT_ID"],
                client_secret=COMPLETE_CREDENTIALS["CLIENT_SECRET"],
            ),
        ),
    ],
    ids=[
        "environment-client-id-only",
        "environment-without-tenant-id",
        "environment-without-client-secret",
        "argument-client-id-only",
        "argument-without-tenant-id",
    ],
)
def test_incomplete_bot_credentials_refuse_start(
    monkeypatch: pytest.MonkeyPatch,
    make_settings: Callable[..., Settings],
    variables: dict[str, str],
    options: AppOptions,
) -> None:
    set_environment(monkeypatch, variables)
    teams_app = App(**options)

    with pytest.raises(StartupRefusedError, match="CLIENT_ID"):
        check_startup(teams_app, make_settings(container_app_name=CONTAINER_APP_NAME))


@pytest.mark.filterwarnings("ignore:skip_auth is deprecated")
@pytest.mark.parametrize(
    ("variables", "options"),
    [
        ({"DANGEROUSLY_ALLOW_UNAUTHENTICATED_REQUESTS": "true"}, AppOptions()),
        ({}, AppOptions(dangerously_allow_unauthenticated_requests=True)),
        ({}, AppOptions(skip_auth=True)),
    ],
    ids=["environment", "argument", "deprecated-skip-auth"],
)
def test_unauthenticated_requests_switch_refuses_start(
    monkeypatch: pytest.MonkeyPatch,
    make_settings: Callable[..., Settings],
    variables: dict[str, str],
    options: AppOptions,
) -> None:
    set_environment(monkeypatch, variables)
    teams_app = App(**options)

    with pytest.raises(StartupRefusedError, match="dangerously_allow_unauthenticated_requests"):
        check_startup(teams_app, make_settings(container_app_name=CONTAINER_APP_NAME))


def test_complete_bot_credentials_start_in_container_app(
    monkeypatch: pytest.MonkeyPatch,
    make_settings: Callable[..., Settings],
    make_app: Callable[[Settings], FastAPI],
) -> None:
    set_environment(monkeypatch, COMPLETE_CREDENTIALS)

    app = make_app(make_settings(container_app_name=CONTAINER_APP_NAME))

    assert isinstance(app, FastAPI)


def test_no_bot_credentials_start_in_container_app(
    make_settings: Callable[..., Settings],
    make_app: Callable[[Settings], FastAPI],
) -> None:
    app = make_app(make_settings(container_app_name=CONTAINER_APP_NAME))

    assert isinstance(app, FastAPI)


def test_incomplete_credentials_start_outside_container_app(
    monkeypatch: pytest.MonkeyPatch,
    make_settings: Callable[..., Settings],
    make_app: Callable[[Settings], FastAPI],
) -> None:
    set_environment(monkeypatch, {"CLIENT_ID": COMPLETE_CREDENTIALS["CLIENT_ID"]})

    app = make_app(make_settings())

    assert isinstance(app, FastAPI)


def test_create_app_runs_the_startup_guards(
    monkeypatch: pytest.MonkeyPatch,
    make_settings: Callable[..., Settings],
    make_app: Callable[[Settings], FastAPI],
) -> None:
    set_environment(monkeypatch, {"CLIENT_ID": COMPLETE_CREDENTIALS["CLIENT_ID"]})

    with pytest.raises(StartupRefusedError):
        make_app(make_settings(container_app_name=CONTAINER_APP_NAME))

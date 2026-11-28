from collections.abc import Callable

from fastapi import FastAPI
from fastapi.testclient import TestClient

from polbot.settings import Settings

MakeSettings = Callable[..., Settings]
MakeApp = Callable[[Settings], FastAPI]


def test_live_answers_200(make_settings: MakeSettings, make_app: MakeApp) -> None:
    app = make_app(make_settings())

    with TestClient(app) as client:
        response = client.get("/health/live")

    assert response.status_code == 200


def test_ready_answers_200_after_startup(make_settings: MakeSettings, make_app: MakeApp) -> None:
    app = make_app(make_settings())

    with TestClient(app) as client:
        response = client.get("/health/ready")

    assert response.status_code == 200

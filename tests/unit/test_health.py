from collections.abc import Callable

from fastapi.testclient import TestClient

from polbot.main import create_app
from polbot.settings import Settings


def test_live_answers_200(make_settings: Callable[..., Settings]) -> None:
    app = create_app(make_settings())

    with TestClient(app) as client:
        response = client.get("/health/live")

    assert response.status_code == 200


def test_ready_answers_200_after_startup(make_settings: Callable[..., Settings]) -> None:
    app = create_app(make_settings())

    with TestClient(app) as client:
        response = client.get("/health/ready")

    assert response.status_code == 200

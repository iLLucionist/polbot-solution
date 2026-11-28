from collections.abc import Callable

from fastapi import FastAPI
from fastapi.testclient import TestClient

from polbot.settings import Settings


def test_messages_endpoint_refuses_activity_without_bot_credentials(
    make_settings: Callable[..., Settings], make_app: Callable[[Settings], FastAPI]
) -> None:
    app = make_app(make_settings())

    with TestClient(app) as client:
        response = client.post("/api/messages", json={"type": "message", "text": "hello"})

    assert response.status_code == 401

from fastapi.testclient import TestClient

from polbot.main import create_app
from polbot.settings import Settings


def test_messages_endpoint_refuses_activity_without_bot_credentials() -> None:
    app = create_app(Settings())

    with TestClient(app) as client:
        response = client.post("/api/messages", json={"type": "message", "text": "hello"})

    assert response.status_code == 401

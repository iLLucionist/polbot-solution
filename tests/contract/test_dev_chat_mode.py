from collections.abc import Callable

import pytest
from pydantic import ValidationError

from polbot.settings import Settings


def test_dev_chat_mode_refused_in_container_app(make_settings: Callable[..., Settings]) -> None:
    with pytest.raises(ValidationError, match="httpChatMode=dev is refused"):
        make_settings(http_chat_mode="dev", container_app_name="any-container-app")


def test_dev_chat_mode_from_environment_refused_in_container_app(
    monkeypatch: pytest.MonkeyPatch, make_settings: Callable[..., Settings]
) -> None:
    monkeypatch.setenv("HTTP_CHAT_MODE", "dev")
    monkeypatch.setenv("CONTAINER_APP_NAME", "any-container-app")

    with pytest.raises(ValidationError, match="httpChatMode=dev is refused"):
        make_settings()

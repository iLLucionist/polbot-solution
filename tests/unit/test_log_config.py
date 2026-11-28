import logging
from collections.abc import Callable, Iterator

import pytest
from microsoft_teams.common.http.client import Client

from polbot.log_config import (
    REQUEST_LOGGERS,
    TEAMS_SDK_LOGGER,
    configure_logging,
    logger_levels,
    request_line_level,
)
from polbot.settings import Settings

MakeSettings = Callable[..., Settings]

AZURE_REQUESTS = "azure.core.pipeline.policies.http_logging_policy"


@pytest.fixture
def restore_logging() -> Iterator[None]:
    loggers = [logging.getLogger(name) for name in ["", TEAMS_SDK_LOGGER, *REQUEST_LOGGERS]]
    saved = [(logger, logger.level, list(logger.filters)) for logger in loggers]
    yield
    for logger, level, filters in saved:
        logger.setLevel(level)
        logger.filters[:] = filters


def test_info_in_container_app_keeps_the_teams_sdk_at_info() -> None:
    levels = logger_levels(logging.INFO, in_container_app=True)

    assert levels == {"": logging.INFO, TEAMS_SDK_LOGGER: logging.INFO}


def test_debug_in_container_app_keeps_the_teams_sdk_at_info() -> None:
    levels = logger_levels(logging.DEBUG, in_container_app=True)

    assert levels == {"": logging.DEBUG, TEAMS_SDK_LOGGER: logging.INFO}


def test_debug_outside_container_app_lets_the_teams_sdk_log_debug() -> None:
    levels = logger_levels(logging.DEBUG, in_container_app=False)

    assert levels[TEAMS_SDK_LOGGER] == logging.DEBUG


def test_request_lines_are_logged_from_warning() -> None:
    assert request_line_level(logging.DEBUG) == logging.WARNING
    assert request_line_level(logging.INFO) == logging.WARNING


def test_request_lines_follow_the_root_above_warning() -> None:
    assert request_line_level(logging.ERROR) == logging.ERROR


def test_configure_logging_sets_the_root_and_the_teams_sdk(
    make_settings: MakeSettings, restore_logging: None
) -> None:
    settings = make_settings(log_level="WARNING")

    configure_logging(settings)

    assert logging.getLogger().level == logging.WARNING
    assert logging.getLogger(TEAMS_SDK_LOGGER).level == logging.WARNING


@pytest.mark.parametrize("name", REQUEST_LOGGERS)
def test_request_lines_stay_held_back_whatever_level_a_library_sets(
    name: str,
    make_settings: MakeSettings,
    restore_logging: None,
    caplog: pytest.LogCaptureFixture,
) -> None:
    configure_logging(make_settings())
    logging.getLogger(name).setLevel(logging.DEBUG)

    with caplog.at_level(logging.DEBUG):
        logging.getLogger(name).info("Request URL: ...")
        logging.getLogger(name).warning("request failed")

    assert caplog.messages == ["request failed"]


def test_httpx2_request_lines_stay_held_back_after_the_teams_sdk_makes_a_client(
    make_settings: MakeSettings, restore_logging: None, caplog: pytest.LogCaptureFixture
) -> None:
    configure_logging(make_settings())
    Client().clone()

    with caplog.at_level(logging.DEBUG):
        logging.getLogger("httpx2").info('HTTP Request: POST https://made-up "HTTP/1.1 200 OK"')

    assert caplog.messages == []

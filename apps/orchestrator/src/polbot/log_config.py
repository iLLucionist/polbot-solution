"""Log levels of the orchestrator: our own from `logLevel`, the SDKs held back (design §16.1).

The app logs IDs, counts and outcomes, never question text, answer text or a read link.
Two kinds of library lines are held back here:
- the Teams SDK writes the whole activity, with question text and sender, at DEBUG; in a
  Container App it stays at INFO or higher, whatever `logLevel` says;
- the Azure SDK and httpx2 (the HTTP client of the OpenAI SDK and of the Teams SDK) log a
  line per request at INFO; they log from WARNING.
"""

import logging

from polbot.settings import Settings

TEAMS_SDK_LOGGER = "microsoft_teams"

# The loggers that write a line per request. They are held back by a filter, not by their
# level: a library may set the level of a logger again at any time, and the Teams SDK does
# so for httpx2 on every send (SDK 2.2.1). A filter stays whatever level is set.
REQUEST_LOGGERS = ("azure.core.pipeline.policies.http_logging_policy", "httpx2")


class MinimumLevelFilter(logging.Filter):
    """Lets through only the records of a logger at `level` or higher."""

    def __init__(self, level: int) -> None:
        """Keep the lowest level that passes."""
        super().__init__()
        self.level = level

    def filter(self, record: logging.LogRecord) -> bool:
        """Return whether the record is at the level or higher."""
        return record.levelno >= self.level


def logger_levels(configured: int, in_container_app: bool) -> dict[str, int]:
    """Return the level of the root logger (the empty name) and of the Teams SDK."""
    teams_sdk = max(configured, logging.INFO) if in_container_app else configured
    return {"": configured, TEAMS_SDK_LOGGER: teams_sdk}


def request_line_level(configured: int) -> int:
    """Return the lowest level of a request line that is logged: WARNING, or the root's above it."""
    return max(configured, logging.WARNING)


def configure_logging(settings: Settings) -> None:
    """Send log lines to stderr, set the level of the root and the Teams SDK, filter the requests.

    Called once at startup: a second call would add a second filter to each request logger.
    """
    configured = logging.getLevelNamesMapping()[settings.log_level]
    logging.basicConfig(level=configured)
    for name, level in logger_levels(configured, settings.in_container_app).items():
        logging.getLogger(name).setLevel(level)
    for name in REQUEST_LOGGERS:
        logging.getLogger(name).addFilter(MinimumLevelFilter(request_line_level(configured)))

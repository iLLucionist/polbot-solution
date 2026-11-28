"""What a failed turn becomes and how it is logged: a reason, a type and a place (design §5.3)."""

import logging
import traceback
from pathlib import Path

from polbot.services.response_channel import DeliveryError
from polbot_contracts.outcome import OutcomeReason

logger = logging.getLogger(__name__)

# The folder our own code is in, on a workstation and in the image.
_OWN_PACKAGE = "polbot"


def failure_reason(error: Exception, deadline_passed: bool) -> OutcomeReason:
    """Return the outcome reason of a turn whose steps were cut off by `error`.

    A passed time limit goes first: whatever error surfaced then, the turn timed out. An
    error that is not a failed delivery counts as a failed dependency, also a fault of our
    own: design §5.3 has no reason of its own for that.
    """
    if deadline_passed:
        return "timeout"
    if isinstance(error, DeliveryError):
        return "delivery_error"
    return "dependency_error"


def error_location(error: Exception) -> str:
    """Return where `error` came from, as `file.py:line in function`, without its message.

    The place is the deepest frame in our own code, so an error raised in a library is
    named by the line of ours that called it; without such a frame it is the deepest frame.
    For a passed time limit this is the line in `handle` that sets the limit: the timings
    in the audit event show which step did not finish.
    """
    frames = traceback.extract_tb(error.__traceback__)
    if not frames:
        return "unknown place"
    own = [frame for frame in frames if _OWN_PACKAGE in Path(frame.filename).parts]
    frame = (own or frames)[-1]
    return f"{Path(frame.filename).name}:{frame.lineno} in {frame.name}"


def describe_error(error: Exception) -> str:
    """Return the type and the place of `error`, as `Type at file.py:line in function`.

    Never the message of the error: it may hold question text or a read link (design
    §16.1). An error that was raised from another one is named by that cause: there it
    went wrong.
    """
    source = error.__cause__ if isinstance(error.__cause__, Exception) else error
    return f"{type(source).__name__} at {error_location(source)}"


def log_failure(turn_id: str, reason: OutcomeReason | None, error: Exception) -> None:
    """Log that a turn failed: its ID, the reason, and the type and place of the error."""
    logger.error("turn %s failed: %s (%s)", turn_id, reason, describe_error(error))

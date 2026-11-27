"""Try a call again while it is refused: a role that was just granted can take minutes to work."""

import time
from collections.abc import Callable


def call_with_retry[T](
    call: Callable[[], T],
    is_refused: Callable[[Exception], bool],
    attempts: int,
    delay_seconds: float,
    sleep: Callable[[float], None] = time.sleep,
) -> T:
    """Return the result of `call`, tried up to `attempts` times while it is refused.

    An error that `is_refused` does not accept goes up at once; a refusal on the last
    attempt goes up as well.
    """
    for _ in range(attempts - 1):
        try:
            return call()
        except Exception as error:
            if not is_refused(error):
                raise
            sleep(delay_seconds)
    return call()

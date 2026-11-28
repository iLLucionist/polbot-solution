"""De-duplication: which activity IDs arrived in the last minutes (design §6, keuze 10b).

Teams delivers a message again when its HTTP request is not answered within about 15
seconds. The memory is that of this one replica: after a restart a redelivered activity
is answered once more, which M0 accepts.
"""

from collections.abc import Callable
from datetime import datetime, timedelta

# How long an activity ID is remembered; Teams delivers again after about 15 seconds.
REDELIVERY_WINDOW = timedelta(minutes=10)


class SeenActivities:
    """Remembers the IDs of the activities that arrived within the window."""

    def __init__(self, now: Callable[[], datetime], window: timedelta) -> None:
        """Keep the clock and how long an ID is remembered."""
        self.now = now
        self.window = window
        self.arrived: dict[str, datetime] = {}

    def first_delivery(self, activity_id: str) -> bool:
        """Remember the ID and return whether this is the first time it arrives.

        IDs that arrived longer ago than the window are forgotten first, so the memory
        holds the last minutes only. A redelivery does not renew the time of its ID.
        """
        # Forget what is older than the window.
        now = self.now()
        self.arrived = {
            known: arrival for known, arrival in self.arrived.items() if now - arrival < self.window
        }

        # Remember this ID when it is new.
        if activity_id in self.arrived:
            return False
        self.arrived[activity_id] = now
        return True

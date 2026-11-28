"""The audit sink of C04: one JSON line per turn in a local file (design §17, §15.3).

In a Container App the Blob sink of C06 takes its place. The file holds question and
answer text, so it stays on the workstation, in the folder Git ignores.
"""

import logging
from pathlib import Path

from polbot_contracts.audit_event import AuditEvent

logger = logging.getLogger(__name__)


class LocalFileAuditSink:
    """Appends each audit event as one JSON line to a local file."""

    def __init__(self, path: Path) -> None:
        """Keep the path of the file; it is created at the first write."""
        self.path = path

    async def write(self, event: AuditEvent) -> None:
        """Append the event as one line; a failed write is logged, not raised (design §15.2).

        The write blocks the event loop briefly: one short line, in dev mode only.
        """
        try:
            with self.path.open("a", encoding="utf-8") as file:
                file.write(event.model_dump_json() + "\n")
        except OSError as error:
            logger.error("audit_write_failed: turn %s (%s)", event.turn_id, type(error).__name__)

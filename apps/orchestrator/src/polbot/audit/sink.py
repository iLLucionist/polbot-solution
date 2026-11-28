"""Audit port: where the audit event of each turn is written (design §15.2)."""

from typing import Protocol

from polbot_contracts.audit_event import AuditEvent


class AuditSink(Protocol):
    """Writes one audit event per turn: a local file in C04, Blob from C06."""

    async def write(self, event: AuditEvent) -> None:
        """Write the event; a sink handles its own write errors and logs them (design §15.2)."""
        ...

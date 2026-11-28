"""Fake of the `AuditSink` port: keeps the events in memory."""

from polbot_contracts.audit_event import AuditEvent


class FakeAuditSink:
    """Collects every audit event written to it."""

    def __init__(self) -> None:
        """Start with no events."""
        self.events: list[AuditEvent] = []

    async def write(self, event: AuditEvent) -> None:
        """Keep the event."""
        self.events.append(event)

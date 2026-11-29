"""Fake of the `ConversationStore` port: keeps sessions in memory and records every write."""

from polbot.conversation.session import Session


class FakeConversationStore:
    """Starts with the given sessions; records each written session with its key."""

    def __init__(self, sessions: dict[tuple[str, str], Session] | None = None) -> None:
        """Keep the sessions to start with, keyed by conversation ID and object ID."""
        self.sessions: dict[tuple[str, str], Session] = dict(sessions or {})
        self.writes: list[tuple[str, str, Session]] = []

    async def read(self, conversation_id: str, user_object_id: str) -> Session | None:
        """Return the session under this key; None when there is none."""
        return self.sessions.get((conversation_id, user_object_id))

    async def write(self, conversation_id: str, user_object_id: str, session: Session) -> None:
        """Record the write and keep the session under this key."""
        self.writes.append((conversation_id, user_object_id, session))
        self.sessions[(conversation_id, user_object_id)] = session

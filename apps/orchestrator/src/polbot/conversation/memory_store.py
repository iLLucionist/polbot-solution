"""Conversation store in the memory of this one replica (design §5.5).

A restart or a new rollout ends every session. There is no clean-up: a 1:1 chat is one
conversation per user and an expired session is replaced at the next question, so the
memory grows with the number of users, not with time. M3 moves the session to shared storage.
"""

from polbot.conversation.session import Session


class MemoryConversationStore:
    """Conversation store port on a dict keyed by the conversation and the user's object ID."""

    def __init__(self) -> None:
        """Start with no sessions."""
        self.sessions: dict[tuple[str, str], Session] = {}

    async def read(self, conversation_id: str, user_object_id: str) -> Session | None:
        """Return the session of this user in this conversation; None when there is none yet."""
        return self.sessions.get((conversation_id, user_object_id))

    async def write(self, conversation_id: str, user_object_id: str, session: Session) -> None:
        """Keep the session of this user in this conversation, in place of the one before."""
        self.sessions[(conversation_id, user_object_id)] = session

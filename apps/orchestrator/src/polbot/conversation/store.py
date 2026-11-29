"""Conversation store port: where the session of a conversation is kept (design §5.5)."""

from typing import Protocol

from polbot.conversation.session import Session


class ConversationStore(Protocol):
    """Reads and writes one session, keyed by the conversation and the user who asks."""

    async def read(self, conversation_id: str, user_object_id: str) -> Session | None:
        """Return the session of this user in this conversation; None when there is none yet."""
        ...

    async def write(self, conversation_id: str, user_object_id: str, session: Session) -> None:
        """Keep the session of this user in this conversation, in place of the one before."""
        ...

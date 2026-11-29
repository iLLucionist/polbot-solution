import asyncio
from datetime import UTC, datetime

from polbot.conversation.memory_store import MemoryConversationStore
from polbot.conversation.session import Session, Turn

CONVERSATION = "a:conversation-1"
USER = "00000000-0000-0000-0000-00000000000c"
OTHER_USER = "00000000-0000-0000-0000-00000000000e"
SESSION = Session(
    turns=(Turn("Hoeveel vakantie-uren heb ik?", "Je hebt 144 uur [1]."),),
    last_turn_at=datetime(2026, 11, 29, 9, 30, tzinfo=UTC),
)


def test_unknown_conversation_has_no_session() -> None:
    store = MemoryConversationStore()

    session = asyncio.run(store.read(CONVERSATION, USER))

    assert session is None


def test_written_session_is_read_back() -> None:
    store = MemoryConversationStore()

    asyncio.run(store.write(CONVERSATION, USER, SESSION))

    assert asyncio.run(store.read(CONVERSATION, USER)) == SESSION


def test_writing_replaces_the_session() -> None:
    store = MemoryConversationStore()
    asyncio.run(store.write(CONVERSATION, USER, SESSION))
    later = Session(turns=(), last_turn_at=datetime(2026, 11, 29, 10, 0, tzinfo=UTC))

    asyncio.run(store.write(CONVERSATION, USER, later))

    assert asyncio.run(store.read(CONVERSATION, USER)) == later


def test_two_users_with_the_same_conversation_id_do_not_share_a_session() -> None:
    store = MemoryConversationStore()

    asyncio.run(store.write(CONVERSATION, USER, SESSION))

    assert asyncio.run(store.read(CONVERSATION, OTHER_USER)) is None

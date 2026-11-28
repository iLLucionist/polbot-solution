import asyncio

from polbot.channels.teams.turns import conversation_lock, start_in_background, wait_for_turns


def test_conversation_keeps_its_one_lock() -> None:
    locks: dict[str, asyncio.Lock] = {}

    first = conversation_lock(locks, "conversation-1")

    assert conversation_lock(locks, "conversation-1") is first


def test_another_conversation_has_a_lock_of_its_own() -> None:
    locks: dict[str, asyncio.Lock] = {}

    first = conversation_lock(locks, "conversation-1")

    assert conversation_lock(locks, "conversation-2") is not first


def test_background_turn_is_kept_until_it_is_done() -> None:
    async def scenario() -> None:
        # Arrange: a turn that runs until released.
        release = asyncio.Event()

        async def turn() -> None:
            await release.wait()

        tasks: set[asyncio.Task[None]] = set()

        # Act
        start_in_background(turn(), tasks)
        kept_while_running = len(tasks)
        release.set()
        await wait_for_turns(tasks)
        await asyncio.sleep(0)

        # Assert
        assert kept_while_running == 1
        assert tasks == set()

    asyncio.run(scenario())


def test_shutdown_waits_until_every_running_turn_is_done() -> None:
    async def scenario() -> None:
        # Arrange: two turns that each note when they are done.
        done: list[str] = []

        async def turn(name: str) -> None:
            await asyncio.sleep(0.01)
            done.append(name)

        tasks: set[asyncio.Task[None]] = set()
        start_in_background(turn("first"), tasks)
        start_in_background(turn("second"), tasks)

        # Act
        await wait_for_turns(tasks)

        # Assert
        assert sorted(done) == ["first", "second"]

    asyncio.run(scenario())


def test_shutdown_without_running_turns_returns_at_once() -> None:
    asyncio.run(wait_for_turns(set()))

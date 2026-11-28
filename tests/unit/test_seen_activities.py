from datetime import UTC, datetime, timedelta

from polbot.channels.teams.seen_activities import SeenActivities

START = datetime(2026, 11, 28, 9, 30, tzinfo=UTC)
TEN_MINUTES = timedelta(minutes=10)


class SetClock:
    """A clock the test sets by hand."""

    def __init__(self) -> None:
        self.time = START

    def now(self) -> datetime:
        return self.time


def test_first_delivery_of_an_activity_is_new() -> None:
    seen = SeenActivities(SetClock().now, TEN_MINUTES)

    assert seen.first_delivery("activity-1")


def test_second_delivery_within_the_window_is_not_new() -> None:
    clock = SetClock()
    seen = SeenActivities(clock.now, TEN_MINUTES)
    seen.first_delivery("activity-1")

    clock.time = START + timedelta(minutes=9, seconds=59)

    assert not seen.first_delivery("activity-1")


def test_another_activity_is_new() -> None:
    seen = SeenActivities(SetClock().now, TEN_MINUTES)
    seen.first_delivery("activity-1")

    assert seen.first_delivery("activity-2")


def test_activity_is_forgotten_after_the_window() -> None:
    clock = SetClock()
    seen = SeenActivities(clock.now, TEN_MINUTES)
    seen.first_delivery("activity-1")

    clock.time = START + TEN_MINUTES

    assert seen.first_delivery("activity-1")
    assert list(seen.arrived) == ["activity-1"]


def test_redelivery_does_not_renew_the_time_of_an_activity() -> None:
    clock = SetClock()
    seen = SeenActivities(clock.now, TEN_MINUTES)
    seen.first_delivery("activity-1")
    clock.time = START + timedelta(minutes=6)
    seen.first_delivery("activity-1")

    clock.time = START + timedelta(minutes=11)

    assert seen.first_delivery("activity-1")

import pytest
from azure.core.exceptions import HttpResponseError

from polbot_corpus.indexing import is_refused
from polbot_corpus.retry import call_with_retry


class Refused(Exception):
    pass


def test_refused_call_is_tried_again_after_the_delay() -> None:
    sleeps: list[float] = []

    def call() -> str:
        if len(sleeps) < 2:
            raise Refused()
        return "ok"

    result = call_with_retry(
        call, lambda error: isinstance(error, Refused), 5, 60, sleep=sleeps.append
    )

    assert result == "ok"
    assert sleeps == [60, 60]


def test_error_that_is_no_refusal_goes_up_at_once() -> None:
    sleeps: list[float] = []

    def call() -> str:
        raise ValueError("broken")

    with pytest.raises(ValueError):
        call_with_retry(call, lambda error: isinstance(error, Refused), 5, 60, sleep=sleeps.append)

    assert sleeps == []


def test_refusal_on_the_last_attempt_goes_up() -> None:
    sleeps: list[float] = []

    def call() -> str:
        raise Refused()

    with pytest.raises(Refused):
        call_with_retry(call, lambda error: isinstance(error, Refused), 3, 60, sleep=sleeps.append)

    assert sleeps == [60, 60]


@pytest.mark.parametrize("status_code", [401, 403])
def test_search_401_and_403_count_as_refused(status_code: int) -> None:
    error = HttpResponseError("refused")
    error.status_code = status_code

    assert is_refused(error)


def test_other_search_errors_are_no_refusal() -> None:
    error = HttpResponseError("bad request")
    error.status_code = 400

    assert not is_refused(error)

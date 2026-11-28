import re
from pathlib import Path

import pytest

from polbot.generation.generator import GenerationError
from polbot.retrieval.security_filter import security_filter
from polbot.services.failure import describe_error, error_location, failure_reason
from polbot.services.response_channel import DeliveryError
from polbot.settings import read_application_config


def test_passed_time_limit_is_a_timeout_whatever_the_error() -> None:
    assert failure_reason(GenerationError("cut off"), deadline_passed=True) == "timeout"


def test_failed_delivery_is_a_delivery_error() -> None:
    assert failure_reason(DeliveryError("no stream"), deadline_passed=False) == "delivery_error"


def test_any_other_error_is_a_dependency_error() -> None:
    assert failure_reason(RuntimeError("bug"), deadline_passed=False) == "dependency_error"


def test_error_in_our_own_code_is_located_where_it_was_raised() -> None:
    with pytest.raises(ValueError) as raised:
        security_filter(())

    location = error_location(raised.value)

    assert re.fullmatch(r"security_filter\.py:\d+ in security_filter", location)


def test_error_in_a_library_is_located_at_the_line_of_ours_that_called_it(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError) as raised:
        read_application_config(tmp_path / "missing.yaml")

    location = error_location(raised.value)

    assert re.fullmatch(r"settings\.py:\d+ in read_application_config", location)


def test_error_outside_our_own_code_is_located_at_its_deepest_frame() -> None:
    with pytest.raises(ZeroDivisionError) as raised:
        _ = 1 / 0

    location = error_location(raised.value)

    assert re.fullmatch(r"test_failure\.py:\d+ in test_error_outside_.*", location)


def test_error_that_was_never_raised_has_no_known_place() -> None:
    assert error_location(RuntimeError("never raised")) == "unknown place"


def test_error_is_described_by_type_and_place_without_its_message() -> None:
    with pytest.raises(ValueError) as raised:
        raise ValueError("a question that must stay out of the logs")

    description = describe_error(raised.value)

    assert re.fullmatch(r"ValueError at test_failure\.py:\d+ in test_error_is_.*", description)


def test_error_raised_from_another_is_described_by_that_cause() -> None:
    with pytest.raises(DeliveryError) as raised:
        try:
            _ = 1 / 0
        except ZeroDivisionError as cause:
            raise DeliveryError("the channel failed to deliver") from cause

    description = describe_error(raised.value)

    assert description.startswith("ZeroDivisionError at test_failure.py:")

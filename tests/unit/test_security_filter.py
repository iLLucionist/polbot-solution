import pytest

from polbot.retrieval.security_filter import security_filter


def test_filter_admits_the_one_entitlement() -> None:
    query_filter = security_filter(("all-employees",))

    assert query_filter == "access/any(a: search.in(a, 'all-employees'))"


def test_filter_joins_several_entitlements_with_commas() -> None:
    query_filter = security_filter(("all-employees", "hr"))

    assert query_filter == "access/any(a: search.in(a, 'all-employees,hr'))"


def test_no_entitlements_gives_no_filter() -> None:
    with pytest.raises(ValueError, match="entitlement"):
        security_filter(())

"""The security filter on the `access` field that every search carries (design §7.3)."""


def security_filter(entitlements: tuple[str, ...]) -> str:
    """Return the OData filter that admits only chunks with one of the entitlements.

    Entitlement names hold no commas or spaces, the separators of `search.in` (design §7.3).

    Raises:
        ValueError: When there are no entitlements: a search without filter is a fault.
    """
    if not entitlements:
        raise ValueError("a search needs at least one entitlement")
    return f"access/any(a: search.in(a, '{','.join(entitlements)}'))"

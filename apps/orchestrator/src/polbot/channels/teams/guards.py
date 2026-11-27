"""Startup guards on the constructed Teams SDK app (design §4.1, Appendix B)."""

from microsoft_teams.api import ClientCredentials, Credentials
from microsoft_teams.apps import App

from polbot.settings import Settings


class StartupRefusedError(RuntimeError):
    """The Teams SDK is set up in a way that must not run in a Container App."""


def refusal_reasons(credentials: Credentials | None, allows_unauthenticated: bool) -> list[str]:
    """Return why the SDK set-up must not run in Azure; an empty list means it may.

    Args:
        credentials: The credentials the SDK resolved; None when there is no client ID.
        allows_unauthenticated: Whether the SDK skips the JWT check on incoming requests.
    """
    reasons: list[str] = []

    # A client ID without secret makes the SDK fall back to a managed identity, and
    # without tenant ID it assumes a multi-tenant app: messages arrive, replies fail.
    complete = isinstance(credentials, ClientCredentials) and bool(credentials.tenant_id)
    if credentials is not None and not complete:
        reasons.append("CLIENT_ID is set without both CLIENT_SECRET and TENANT_ID")

    # The switch turns off the check that a request comes from the Bot Connector.
    if allows_unauthenticated:
        reasons.append("dangerously_allow_unauthenticated_requests is on")
    return reasons


def check_startup(teams_app: App, settings: Settings) -> None:
    """Refuse to start in a Container App when the SDK credentials or options are unsafe.

    The check reads what the SDK resolved, not our own variables: the SDK also takes
    values from the environment, a .env file and deprecated arguments.

    Raises:
        StartupRefusedError: In a Container App, when `refusal_reasons` finds anything.
    """
    # Outside Azure every set-up may run, so a developer can test locally.
    if not settings.in_container_app:
        return

    # Refuse with all reasons at once.
    reasons = refusal_reasons(
        teams_app.credentials, teams_app.options.dangerously_allow_unauthenticated_requests
    )
    if reasons:
        raise StartupRefusedError("; ".join(reasons))

import pytest
from tests.chat_turn import PRINCIPAL
from tests.teams_turn import message

from polbot.channels.teams.principal import channel_of, principal_of, tenant_id_of

OTHER_TENANT = "00000000-0000-0000-0000-0000000000aa"


def test_principal_holds_sender_tenant_and_channel_of_the_activity() -> None:
    assert principal_of(message()) == PRINCIPAL


def test_tenant_in_the_conversation_alone_is_enough() -> None:
    activity = message(channel_data_tenant=None)

    assert tenant_id_of(activity) == PRINCIPAL.tenant_id


def test_tenant_in_the_channel_data_alone_is_enough() -> None:
    activity = message(conversation_tenant=None)

    assert tenant_id_of(activity) == PRINCIPAL.tenant_id


def test_two_different_tenants_give_an_empty_tenant_id() -> None:
    activity = message(channel_data_tenant=OTHER_TENANT)

    assert principal_of(activity).tenant_id == ""


def test_no_tenant_at_all_gives_an_empty_tenant_id() -> None:
    activity = message(conversation_tenant=None, channel_data_tenant=None)

    assert principal_of(activity).tenant_id == ""


def test_activity_without_channel_data_reads_the_tenant_of_the_conversation() -> None:
    activity = message().model_copy(update={"channel_data": None})

    assert tenant_id_of(activity) == PRINCIPAL.tenant_id


def test_missing_object_id_gives_an_empty_tenant_id() -> None:
    principal = principal_of(message(object_id=None))

    assert (principal.object_id, principal.tenant_id) == ("", "")


@pytest.mark.parametrize(
    ("conversation_type", "channel"),
    [
        ("personal", "teams_personal"),
        ("groupChat", "teams_group"),
        ("channel", "teams_group"),
        ("something new", "teams_group"),
        (None, "teams_group"),
    ],
)
def test_only_the_personal_conversation_type_is_the_personal_channel(
    conversation_type: str | None, channel: str
) -> None:
    assert channel_of(conversation_type) == channel


def test_group_chat_gives_a_principal_on_the_group_channel() -> None:
    activity = message(conversation_type="groupChat")

    assert principal_of(activity).channel == "teams_group"

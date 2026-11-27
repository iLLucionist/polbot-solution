from microsoft_teams.api import Account, ConversationAccount, MessageActivity

from polbot.channels.teams.echo import describe_activity


def test_activity_log_line_has_ids_and_no_text() -> None:
    activity = MessageActivity(
        id="activity-1",
        text="a question that must stay out of the logs",
        from_=Account(id="user-1", aad_object_id="object-1"),
        recipient=Account(id="bot-1"),
        conversation=ConversationAccount(id="conversation-1", tenant_id="tenant-1"),
    )

    line = describe_activity(activity)

    assert "activity-1" in line
    assert "tenant-1" in line
    assert "object-1" in line
    assert "question" not in line

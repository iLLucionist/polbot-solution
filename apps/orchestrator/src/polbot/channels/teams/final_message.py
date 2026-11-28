"""The final message of a turn in Teams: text, sources, AI label and buttons (design §4.1).

`ChatService` decides what the final answer holds; these functions only shape it for Teams.
The same message closes a stream or goes out as a plain message.
"""

from microsoft_teams.api import (
    CardAction,
    CardActionType,
    CitationAppearance,
    MessageActivityInput,
    SuggestedActions,
)

from polbot.channels.teams.citations import citation_abstract, citation_name, first_citations
from polbot.services.response_channel import FinalAnswer

# Teams shows at most three suggested actions in a 1:1 chat.
MAX_FOLLOW_UP_ACTIONS = 3


def closing_text(shown: str, answer: FinalAnswer) -> str:
    """Return the text of the final answer as it goes below `shown`, the text already there.

    Below text it starts on a new paragraph; without text above it, it stands alone.
    """
    return f"\n\n{answer.text}" if shown else answer.text


def follow_up_actions(questions: tuple[str, ...], sender_id: str) -> SuggestedActions:
    """Return the follow-up questions as buttons for the sender, at most three.

    A click sends the question as a normal message of the user (`imBack`), so the title
    and the value are both the question (design §5.4 point 7).
    """
    actions = [
        CardAction(type=CardActionType.IM_BACK, title=question, value=question)
        for question in questions[:MAX_FOLLOW_UP_ACTIONS]
    ]
    return SuggestedActions(to=[sender_id], actions=actions)


def final_message(
    text: str, answer: FinalAnswer, with_ai_label: bool, sender_id: str
) -> MessageActivityInput:
    """Build the Teams message with `text` and the sources and questions of the final answer.

    Args:
        text: The text of the message.
        answer: The final answer; its sources become citations, its questions buttons.
        with_ai_label: Whether the message holds text of the model.
        sender_id: The Teams ID of the user who sees the buttons.
    """
    message = MessageActivityInput(text=text)

    # Each source under the fragment number it has in the text: Teams links them by it.
    for citation in first_citations(answer.citations):
        appearance = CitationAppearance(
            name=citation_name(citation.title, citation.section, citation.page),
            abstract=citation_abstract(citation.content),
            url=citation.url,
        )
        message.add_citation(citation.number, appearance)

    # The AI label only on text of the model; buttons only when there are questions.
    if with_ai_label:
        message.add_ai_generated()
    if answer.follow_up_questions:
        message.with_suggested_actions(follow_up_actions(answer.follow_up_questions, sender_id))
    return message


def stream_final(streamed: str, answer: FinalAnswer, sender_id: str) -> MessageActivityInput:
    """Build the message that closes a stream: the text of the final answer below `streamed`.

    The notice of a turn that was not answered goes below the streamed text too: whether
    Teams can replace streamed text is not known until the trial of C11 (design §5.4 point 4).
    """
    return final_message(closing_text(streamed, answer), answer, bool(streamed), sender_id)


def plain_final(streamed: str, answer: FinalAnswer, sender_id: str) -> MessageActivityInput:
    """Build the one plain message for a chat that took no stream: the complete answer.

    That is the text that was streamed, then the text of the final answer. A final answer
    that replaces the streamed text stands alone: a new message can leave that text out.
    """
    kept = "" if answer.replaces_streamed_text else streamed
    return final_message(kept + closing_text(kept, answer), answer, bool(kept), sender_id)

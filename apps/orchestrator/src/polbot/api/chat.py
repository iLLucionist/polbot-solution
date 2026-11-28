"""`POST /v1/chat` in dev mode: no token, the principal from local config (design §5.2)."""

from collections.abc import Callable

from fastapi import APIRouter

from polbot.api.collecting_channel import CollectingChannel, collected_response
from polbot.auth.principal import Principal
from polbot.models.chat import ChatRequest, ChatResponse
from polbot.services.chat_service import ChatService
from polbot.settings import Settings


def dev_principal(settings: Settings) -> Principal:
    """Return the principal of dev mode: the builder, in the configured tenant, on `http`.

    No token is checked in dev mode, so `auth_source` names the token that M1 will check.

    Raises:
        ValueError: When `builderObjectId` is not set; the app then refuses to start.
    """
    if settings.builder_object_id is None:
        raise ValueError("httpChatMode=dev needs builderObjectId")
    return Principal(
        tenant_id=settings.tenant_id,
        object_id=settings.builder_object_id,
        auth_source="entra_token",
        channel="http",
    )


def create_chat_router(
    chat_service: ChatService, principal: Principal, new_id: Callable[[], str]
) -> APIRouter:
    """Return the route `POST /v1/chat`, which asks every question as `principal`.

    `new_id` gives the message ID of each answer.
    """
    router = APIRouter(prefix="/v1")

    # Without a token every outcome is HTTP 200, with outcome and reason in the JSON
    # answer; the status codes of design §5.3 come with token validation in M1.
    @router.post("/chat")
    async def chat(request: ChatRequest) -> ChatResponse:
        """Run one turn for the question and answer with what the channel collected."""
        channel = CollectingChannel(message_id=new_id())
        turn_id = await chat_service.handle(
            principal, request.question, channel, request.conversation_id
        )
        return collected_response(channel, turn_id)

    return router

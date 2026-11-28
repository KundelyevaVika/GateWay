"""HTTP adapter for src.agent.chat_service.ChatService.

Include router in the existing FastAPI app. Initialize app.state.chat_service
with create_chat_service() in the application's lifespan before serving requests.
The lifespan context manager owns and closes the HTTP client.
"""
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from src.agent.chat_service import AgentError, ChatService

router = APIRouter(tags=["chat"])

_ERROR_STATUS = {
    "context_too_large": 413,
    "invalid_response": 502,
    "llm_timeout": 504,
    "llm_unavailable": 503,
    "agent_timeout": 504,
}


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_message: str = Field(
        min_length=1, max_length=4000,
        validation_alias=AliasChoices("user_message", "message"),
    )
    user_context: dict[str, Any] = Field(
        default_factory=dict,
        validation_alias=AliasChoices("user_context", "context"),
    )
    flight_data: dict[str, Any] | None = None


@router.post("/chat")
async def chat(body: ChatRequest, request: Request) -> dict:
    """Forward passenger input and convert known agent failures to HTTP errors."""
    if not body.user_message.strip():
        raise HTTPException(status_code=422, detail={
            "code": "empty_message", "message": "The message must not be blank",
        })
    service: ChatService | None = getattr(request.app.state, "chat_service", None)
    if service is None:
        raise HTTPException(status_code=503, detail={
            "code": "agent_not_ready", "message": "The chat service is not initialized",
        })
    try:
        return await service.handle_user_message(
            user_message=body.user_message,
            user_context=body.user_context,
            flight_data=body.flight_data,
        )
    except AgentError as exc:
        status = _ERROR_STATUS.get(exc.code, 500)
        message = str(exc) if status != 500 else "An internal agent error occurred"
        raise HTTPException(status_code=status, detail={
            "code": exc.code, "message": message,
        }) from None

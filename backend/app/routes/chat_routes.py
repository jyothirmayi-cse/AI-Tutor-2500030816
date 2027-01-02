from fastapi import APIRouter, Depends

from app.core.security import get_current_user
from app.schemas.chat_schema import ChatRequest, ChatResponse
from app.controllers.chat_controller import chat_controller

router = APIRouter(prefix="/chat", tags=["AI Tutor Chat"])


@router.post(
    "/ask",
    response_model=ChatResponse,
    summary="Ask the AI Tutor",
    description="Send a message to the AI Tutor. Omit conversation_id to start a conversation or provide it to continue an existing one. Requires a Bearer access token."
)
def ask_question(
    chat_data: ChatRequest,
    current_user=Depends(get_current_user)
):
    # Never trust a user ID supplied by the client.
    authenticated_request = chat_data.model_copy(
        update={"user_id": str(current_user["_id"])}
    )
    return chat_controller(authenticated_request)


# ============================================================
# 1. IMPORT REQUIRED MODULES
# ============================================================

from fastapi import APIRouter

from app.schemas.chat_schema import (
    ChatRequest,
    ChatResponse
)

from app.controllers.chat_controller import chat_controller


# ============================================================
# 2. CHAT ROUTER CONFIGURATION
# ============================================================

router = APIRouter(
    prefix="/chat",
    tags=["AI Tutor Chat"]
)


# ============================================================
# 3. ASK THE AI TUTOR
# ============================================================

@router.post(
    "/ask",
    response_model=ChatResponse,
    summary="Ask the AI Tutor",
    description=(
        "Accepts a learner's question and creates or continues "
        "a conversation. Generates an answer using the configured "
        "LLM provider, such as Gemini or Ollama, and stores "
        "conversation messages and usage information in MongoDB."
    )
)
def ask_question(chat_data: ChatRequest):
    """
    Receives the learner's chat request and forwards it
    to the chat controller for processing.
    """

    return chat_controller(
        chat_data
    )

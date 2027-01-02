from fastapi import APIRouter, Depends

from app.core.security import get_current_user
from fastapi import HTTPException, status

from app.schemas.chat_schema import ChatRequest, ChatResponse, ToolExecutionRequest
from app.services.prompt_quality_service import execute_tutor_tool
from app.controllers.chat_controller import chat_controller

router = APIRouter(prefix="/chat")


@router.get(
    "/prompt-options",
    summary="Get supported AI Tutor prompt options",
    description="Returns the prompt modes and response controls accepted by POST /chat/ask. Does not expose internal system prompts.",
        tags=["Shared - AI Tutor"])
def get_prompt_options(current_user=Depends(get_current_user)):
    return {
        "success": True,
        "prompt_modes": [
            {
                "value": "zero_shot",
                "description": "Answer without inserting examples.",
            },
            {
                "value": "one_shot",
                "description": "Use one topic-matched example.",
            },
            {
                "value": "few_shot",
                "description": "Use up to two topic-matched examples.",
            },
        ],
        "response_formats": ["text", "json"],
        "reasoning_mode": {
            "available": True,
            "description": "Requests concise visible solution steps, not hidden chain-of-thought.",
        },
        "enable_llm_judge": {
            "available": True,
            "description": "Requests an advisory second-model review; human verification remains required.",
        },
        "apply_options_to": "POST /chat/ask",
    }


@router.post(
    "/ask",
    response_model=ChatResponse,
    summary="Ask the AI Tutor",
    description="Send a message to the AI Tutor. Omit conversation_id to start a conversation or provide it to continue an existing one. Requires a Bearer access token.",
        tags=["Learner - AI Tutor"])
def ask_question(
    chat_data: ChatRequest,
    current_user=Depends(get_current_user)
):
    # Never trust a user ID supplied by the client.
    authenticated_request = chat_data.model_copy(
        update={"user_id": str(current_user["_id"])}
    )
    return chat_controller(authenticated_request, current_user)


@router.post(
    "/tools/execute",
    summary="Execute an allowlisted AI Tutor tool",
    description=(
        "Executes an allowlisted course-material or quiz-retrieval tool. The quiz tool returns active questions without answer keys. Course-material retrieval searches completed "
        "course materials accessible to the authenticated user. Material retrieval requires a `query` "
        "and optionally accepts a `course_id`. Permissions are derived from the "
        "authenticated account; a client-supplied course ID does not grant access."
    ),
        tags=["Shared - AI Tutor"])
def execute_tool(
    request: ToolExecutionRequest,
    current_user=Depends(get_current_user)
):
    try:
        return execute_tutor_tool(
            tool_name=request.tool_name,
            arguments=request.arguments,
            current_user=current_user,
        )
    except PermissionError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

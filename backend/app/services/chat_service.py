# ============================================================
# 1. IMPORT REQUIRED LIBRARIES
# ============================================================

import logging
import json

from datetime import datetime, timezone

from app.core.config import settings

from app.services import course_service

from app.repositories import (
    user_repository,
    conversation_repository,
    message_repository,
    usage_repository,
)

from app.models.conversation_model import create_conversation_document
from app.models.message_model import create_message_document
from app.models.usage_model import create_usage_document

from app.services.llm_service import generate_response
from app.prompts.tutor_prompts import build_course_prompt
from app.services.prompt_quality_service import (
    validate_structured_output,
    evaluate_answer_checklist,
    judge_answer,
)


logger = logging.getLogger(__name__)


# ============================================================
# 2. CHAT CONFIGURATION
# ============================================================

# Maximum number of previous messages included in the prompt.
MAX_HISTORY_MESSAGES = settings.CHAT_MAX_HISTORY_MESSAGES


# ============================================================
# 3. AI TUTOR SYSTEM INSTRUCTION
# ============================================================

SYSTEM_INSTRUCTION = """
You are an AI Tutor.

Your responsibilities:
1. Explain technical and academic concepts clearly.
2. Use simple language appropriate for students.
3. Provide examples when they help understanding.
4. Break complex topics into logical steps.
5. Use code examples when the question is programming-related.
6. Do not invent facts, results, or references.
7. If a question is unclear, ask the learner for clarification.
8. Maintain the context of the ongoing conversation.
"""


# ============================================================
# 4. BUILD CONVERSATION PROMPT
# ============================================================

def _build_prompt(
    previous_messages: list,
    current_question: str,
    prompt_mode: str = "zero_shot",
    user_role: str = "learner",
    reasoning_mode: bool = False,
    course_id: str = "dsa",
) -> str:
    """
    Prepare conversation history and pass dynamic values to the
    reusable CO4 prompt templates.

    The prompt template file owns the teaching instructions.
    This service only prepares conversation-specific values.
    """

    history_lines = []

    for message in previous_messages[-MAX_HISTORY_MESSAGES:]:

        role = message.get("role", "unknown")
        content = message.get("content", "")

        if role not in {"user", "assistant"} or not content:
            continue

        role_label = (
            "Student"
            if role == "user"
            else "AI Tutor"
        )

        history_lines.append(
            f"{role_label}: {content}"
        )

    history = (
        "\n".join(history_lines)
        if history_lines
        else "No previous conversation."
    )

    return build_course_prompt(
        question=current_question,
        prompt_mode=prompt_mode,
        conversation_history=history,
        learning_context="",
        difficulty="beginner",
        user_role=user_role,
        reasoning_mode=reasoning_mode,
        course_id=course_id,
    )

# ============================================================
# 5. CALCULATE TOKEN USAGE AND API COST
# ============================================================

def _calculate_usage(llm_result: dict) -> dict:
    """
    Calculates token usage and estimated Gemini API cost.

    Ollama also returns token counts when available.
    Gemini pricing is applied only to Gemini requests.
    """

    input_tokens = llm_result.get(
        "input_tokens", 0
    )

    output_tokens = llm_result.get(
        "output_tokens", 0
    )

    thoughts_tokens = llm_result.get(
        "thoughts_tokens", 0
    )

    tool_use_prompt_tokens = llm_result.get(
        "tool_use_prompt_tokens", 0
    )

    total_tokens = llm_result.get(
        "total_tokens", 0
    )

    provider = llm_result.get(
        "provider",
        settings.LLM_PROVIDER
    )

    # Gemini thinking tokens are included in billable output tokens.
    billable_output_tokens = (
        output_tokens + thoughts_tokens
    )

    # Do not apply Gemini pricing to local Ollama inference.
    if provider == "gemini":

        input_cost = (
            input_tokens
            * settings.GEMINI_INPUT_PRICE_PER_MILLION
        ) / 1_000_000

        output_cost = (
            billable_output_tokens
            * settings.GEMINI_OUTPUT_PRICE_PER_MILLION
        ) / 1_000_000

    else:

        input_cost = 0.0
        output_cost = 0.0

    return {

        "model": llm_result["model"],

        "input_tokens": input_tokens,

        "output_tokens": output_tokens,

        "thoughts_tokens": thoughts_tokens,

        "tool_use_prompt_tokens": tool_use_prompt_tokens,

        "total_tokens": total_tokens,

        "input_cost_usd": round(
            input_cost,
            8
        ),

        "output_cost_usd": round(
            output_cost,
            8
        ),

        "total_cost_usd": round(
            input_cost + output_cost,
            8
        ),
    }


# ============================================================
# 6. PROCESS AI TUTOR CHAT REQUEST
# ============================================================

def process_chat(chat_data, current_user: dict):
    """
    Processes an AI Tutor chat request.

    Workflow:
        1. Validate the user.
        2. Create or retrieve the conversation.
        3. Retrieve previous messages.
        4. Construct the prompt.
        5. Generate the response through the common LLM service.
        6. Calculate token usage and estimated cost.
        7. Persist messages and usage information.
        8. Update the conversation timestamp.

    The selected LLM provider is controlled through .env.
    """

    # --------------------------------------------------------
    # STEP 1: Validate authenticated identity and course access
    # --------------------------------------------------------

    authenticated_user_id = str(current_user.get("_id", ""))
    if authenticated_user_id != str(chat_data.user_id):
        raise ValueError("Authenticated user identity mismatch.")

    user = user_repository.find_user_by_id(
        authenticated_user_id
    )

    if not user:
        raise ValueError(
            "User not found."
        )

    if not user.get("is_active", False):
        raise ValueError(
            "User account is inactive."
        )

    # Every chat request must target a real course the account can access.
    course_service.get_course_for_user(chat_data.course_id, current_user)

    question = chat_data.question.strip()

    if not question:
        raise ValueError(
            "Question cannot be empty."
        )

    # --------------------------------------------------------
    # STEP 2: Create or retrieve conversation
    # --------------------------------------------------------

    if chat_data.conversation_id:

        conversation = (
            conversation_repository.find_conversation_by_id(
                chat_data.conversation_id
            )
        )

        if not conversation:
            raise ValueError(
                "Conversation not found."
            )

        if conversation.get("user_id") != chat_data.user_id:

            raise ValueError(
                "Conversation does not belong to this user."
            )

        conversation_id = chat_data.conversation_id

    else:

        conversation_document = create_conversation_document(
            user_id=chat_data.user_id,
            title=question[:50]
        )

        conversation_id = (
            conversation_repository.create_conversation(
                conversation_document
            )
        )

    # --------------------------------------------------------
    # STEP 3: Retrieve previous conversation messages
    # --------------------------------------------------------

    previous_messages = (
        message_repository.get_conversation_messages(
            conversation_id
        )
    )

    # --------------------------------------------------------
    # STEP 4: Construct the LLM prompt
    # --------------------------------------------------------

    prompt = _build_prompt(
        previous_messages=previous_messages,
        current_question=question,
        prompt_mode=chat_data.prompt_mode,
        user_role=user.get("role"),
        reasoning_mode=chat_data.reasoning_mode,
        course_id=chat_data.course_id,
    )

    # --------------------------------------------------------
    # STEP 5: Generate response using configured LLM
    # --------------------------------------------------------

    logger.info(
        "Processing chat request. "
        "User=%s Conversation=%s Provider=%s",
        chat_data.user_id,
        conversation_id,
        settings.LLM_PROVIDER
    )

    if chat_data.response_format == "json":
        prompt += """

OUTPUT CONTRACT: Return only one valid JSON object with exactly these fields:
concept (string), explanation (string), code_example (string), complexity (string), practice_question (string).
Do not wrap the JSON in Markdown or add text outside the object.
"""

    llm_result = generate_response(
        prompt
    )

    answer = llm_result.get(
        "answer"
    )

    if not isinstance(answer, str) or not answer.strip():

        raise RuntimeError(
            "The configured LLM returned an empty response."
        )

    answer = answer.strip()

    structured_output = None
    if chat_data.response_format == "json":
        structured_output = validate_structured_output(answer)
        answer = json.dumps(structured_output, ensure_ascii=False)

    evaluation = evaluate_answer_checklist(question, answer)
    if chat_data.enable_llm_judge:
        evaluation["llm_judge"] = judge_answer(question, answer)

    # --------------------------------------------------------
    # STEP 6: Calculate token usage and estimated cost
    # --------------------------------------------------------

    usage = _calculate_usage(
        llm_result
    )

    # --------------------------------------------------------
    # STEP 7: Persist messages and usage information
    # --------------------------------------------------------

    # These are separate MongoDB writes. They are not an atomic
    # transaction unless MongoDB transactions are configured.

    try:

        # Save student message.
        user_message = create_message_document(
            conversation_id=conversation_id,
            user_id=chat_data.user_id,
            role="user",
            content=question
        )

        message_repository.create_message(
            user_message
        )

        # Save AI Tutor response.
        assistant_message = create_message_document(
            conversation_id=conversation_id,
            user_id=chat_data.user_id,
            role="assistant",
            content=answer
        )

        message_repository.create_message(
            assistant_message
        )

        # Save model usage information.
        usage_document = create_usage_document(
            user_id=chat_data.user_id,
            conversation_id=conversation_id,
            model=usage["model"],
            input_tokens=usage["input_tokens"],
            output_tokens=usage["output_tokens"],
            thoughts_tokens=usage["thoughts_tokens"],
            tool_use_prompt_tokens=usage["tool_use_prompt_tokens"],
            total_tokens=usage["total_tokens"],
            input_cost_usd=usage["input_cost_usd"],
            output_cost_usd=usage["output_cost_usd"],
            total_cost_usd=usage["total_cost_usd"]
        )

        usage_repository.create_usage_record(
            usage_document
        )

        # Update conversation activity timestamp.
        conversation_repository.update_conversation(
            conversation_id,
            {
                "updated_at": datetime.now(timezone.utc)
            }
        )

    except Exception as error:

        logger.exception(
            "Chat response generated but persistence failed. "
            "User=%s Conversation=%s",
            chat_data.user_id,
            conversation_id
        )

        raise RuntimeError(
            "The response was generated, but saving the conversation "
            "failed. Please check the conversation before retrying."
        ) from error

    # --------------------------------------------------------
    # STEP 8: Log successful completion
    # --------------------------------------------------------

    logger.info(
        "Chat request completed successfully. "
        "User=%s Conversation=%s Model=%s TotalTokens=%s",
        chat_data.user_id,
        conversation_id,
        usage["model"],
        usage["total_tokens"]
    )

    # --------------------------------------------------------
    # STEP 9: Return existing chat response structure
    # --------------------------------------------------------

    return {
        "success": True,
        "conversation_id": conversation_id,
        "question": question,
        "answer": answer,
        "usage": usage,
        "structured_output": structured_output,
        "evaluation": evaluation
    }
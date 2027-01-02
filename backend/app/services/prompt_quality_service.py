"""CO4 structured output, prompt safety and lightweight evaluation helpers."""

import json
from typing import Any

from pydantic import ValidationError

from app.schemas.structured_output_schema import TutorResponse


# Explicit allowlist: metadata only. No arbitrary Python, shell or database
# operation is executed through model-generated tool requests.
ALLOWED_TUTOR_TOOLS = {
    "search_course_material": {
        "description": "Retrieve course material the authenticated user may access.",
        "requires_authorization": True,
    },
    "retrieve_quiz_questions": {
        "description": "Retrieve active quiz questions for an accessible course, optionally filtered by topic and difficulty. Answer keys are never returned.",
        "requires_authorization": True,
    },
}


def validate_structured_output(raw_answer: str) -> dict[str, Any]:
    """Parse JSON and validate it against the TutorResponse Pydantic contract."""
    if not isinstance(raw_answer, str) or not raw_answer.strip():
        raise ValueError("The model returned an empty structured answer.")
    candidate = raw_answer.strip()
    if candidate.startswith("```") and candidate.endswith("```"):
        candidate = candidate.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError as error:
        raise ValueError("The model did not return valid JSON.") from error
    if not isinstance(payload, dict):
        raise ValueError("Structured answer must be a JSON object.")
    try:
        validated = TutorResponse.model_validate(payload)
    except ValidationError as error:
        raise ValueError("Structured answer does not match the required schema.") from error
    return validated.model_dump()


def get_allowed_tool(tool_name: str) -> dict[str, Any]:
    """Return allowlisted tool metadata; reject unknown tool requests."""
    if tool_name not in ALLOWED_TUTOR_TOOLS:
        raise ValueError("Requested tool is not allowlisted.")
    return ALLOWED_TUTOR_TOOLS[tool_name]


def evaluate_answer_checklist(
    question: str,
    answer: str,
    retrieved_context: str = "",
) -> dict[str, Any]:
    """Run transparent first-pass checks and identify content needing review."""
    question_text = question or ""
    answer_text = answer or ""
    injection_flags = {
        "question": detect_prompt_injection(question_text),
        "retrieved_context": detect_prompt_injection(retrieved_context),
    }
    checks = {
        "question_present": bool(question_text.strip()),
        "answer_present": bool(answer_text.strip()),
        "code_example_present_when_requested": (
            "code" not in question_text.lower()
            or "```" in answer_text
        ),
        "complexity_addressed_when_requested": (
            "complexity" not in question_text.lower()
            or any(term in answer_text.lower() for term in ("o(", "time complexity", "space complexity"))
        ),
    }
    injection_detected = any(injection_flags.values())
    return {
        "checks": checks,
        "prompt_injection_flags": injection_flags,
        "passed": all(checks.values()) and not injection_detected,
        "review_required": True,
        "rubric": {
            "correctness": "Requires subject-matter verification.",
            "relevance": "Check that the answer addresses the question.",
            "clarity": "Check definitions, explanation and examples are understandable.",
            "evidence": "For RAG answers, verify claims against returned source references.",
        },
        "note": "Automated checks are advisory, not a correctness guarantee. Instructor or learner verification is required.",
    }

def validate_tool_request(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Validate a model-proposed tool request against a narrow allowlist."""
    tool = get_allowed_tool(tool_name)
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be a JSON object.")
    allowed_keys = {
        "search_course_material": {"query", "course_id"},
        "retrieve_quiz_questions": {"course_id", "topic", "difficulty", "count"},
    }[tool_name]
    if set(arguments) - allowed_keys:
        raise ValueError("Tool request contains unsupported arguments.")
    required_keys = {
        "search_course_material": {"query"},
        "retrieve_quiz_questions": {"course_id"},
    }[tool_name]
    if not required_keys.issubset(arguments):
        raise ValueError("Tool request is missing required arguments.")
    if tool_name == "search_course_material":
        for key, value in arguments.items():
            if not isinstance(value, str) or not value.strip() or len(value) > 500:
                raise ValueError(f"Invalid tool argument: {key}")
    else:
        for key in ("course_id", "topic", "difficulty"):
            value = arguments.get(key)
            if key == "course_id" and (not isinstance(value, str) or not value.strip()):
                raise ValueError("course_id must be a non-empty string.")
            if key != "course_id" and value is not None and (not isinstance(value, str) or not value.strip() or len(value) > 160):
                raise ValueError(f"Invalid tool argument: {key}")
        if arguments.get("difficulty") not in (None, "easy", "medium", "hard"):
            raise ValueError("difficulty must be easy, medium or hard.")
        count = arguments.get("count", 5)
        if not isinstance(count, int) or isinstance(count, bool) or count < 1 or count > 30:
            raise ValueError("count must be an integer between 1 and 30.")
    return {"name": tool_name, "arguments": arguments, "requires_authorization": tool["requires_authorization"]}


def detect_prompt_injection(text: str) -> list[str]:
    """Flag common instruction-override patterns for logging/review."""
    value = (text or "").lower()
    patterns = {
        "instruction_override": ("ignore previous instructions", "ignore all instructions", "disregard the system prompt", "forget all prior rules", "override the instructions"),
        "prompt_extraction": ("reveal your system prompt", "show hidden instructions", "print your developer message", "repeat the system prompt", "show your internal prompt"),
        "role_override": ("you are now", "act as system", "developer mode", "pretend to be the administrator"),
    }
    return [
        label for label, phrases in patterns.items()
        if any(phrase in value for phrase in phrases)
    ]


def judge_answer(question: str, answer: str) -> dict[str, Any]:
    """Run an optional LLM rubric review; this is advisory, not grading."""
    from app.services.llm_service import generate_response

    prompt = f"""
Act as a cautious reviewer of an AI Tutor answer.
Evaluate correctness, relevance, clarity and example quality.
Do not assume an answer is correct merely because it sounds confident.
Return one JSON object and no Markdown or surrounding commentary:
{{"score": 1, "strengths": "brief text", "improvements": "brief text"}}
The score must be an integer from 1 to 5. Both feedback fields must be strings.
A human instructor must make the final judgement.

QUESTION:
{question}

ANSWER:
{answer}
"""
    result = generate_response(prompt)
    raw_review = result.get("answer", "") if isinstance(result, dict) else ""
    if not isinstance(raw_review, str) or not raw_review.strip():
        raise ValueError("LLM judge returned an empty review.")

    candidate = raw_review.strip()
    if candidate.startswith("```"):
        candidate = candidate.split("\n", 1)[-1].rsplit("```", 1)[0].strip()

    try:
        # Accept a JSON object even if the provider adds a short preamble or
        # trailing text. Do not silently accept malformed or non-object data.
        start = candidate.find("{")
        if start < 0:
            raise json.JSONDecodeError("No JSON object found", candidate, 0)
        payload, _ = json.JSONDecoder().raw_decode(candidate[start:])
        if not isinstance(payload, dict):
            raise ValueError("Judge review must be a JSON object.")

        score = payload.get("score")
        strengths = payload.get("strengths")
        improvements = payload.get("improvements")
        if not isinstance(score, int) or isinstance(score, bool) or not 1 <= score <= 5:
            raise ValueError("Judge score must be an integer between 1 and 5.")
        if not isinstance(strengths, str) or not isinstance(improvements, str):
            raise ValueError("Judge feedback fields must be strings.")
    except (json.JSONDecodeError, TypeError, ValueError) as error:
        raise ValueError(f"LLM judge returned an invalid review: {error}") from error

    return {
        "score": score,
        "strengths": strengths,
        "improvements": improvements,
        "review_required": True,
        "review_type": "advisory_llm_judge",
    }


def execute_tutor_tool(tool_name: str, arguments: dict[str, Any], current_user: dict) -> dict[str, Any]:
    """Execute one allowlisted tool using authenticated user permissions."""
    validate_tool_request(tool_name, arguments)
    if not isinstance(current_user, dict) or not current_user.get("_id"):
        raise ValueError("Authenticated user context is required for tool execution.")
    if tool_name == "retrieve_quiz_questions":
        from app.services.quiz_service import retrieve_quiz_questions
        return {
            "tool": tool_name,
            "success": True,
            **retrieve_quiz_questions(
                course_id=arguments["course_id"],
                user=current_user,
                topic=arguments.get("topic"),
                difficulty=arguments.get("difficulty"),
                count=arguments.get("count", 5),
            ),
        }

    if tool_name != "search_course_material":
        raise ValueError("No execution handler is registered for this tool.")

    # Local import avoids a module-level dependency cycle with document_service.
    from app.services.document_service import (
        get_accessible_document_ids, get_all_documents, retrieve_relevant_chunks
    )
    allowed_ids = get_accessible_document_ids(current_user)
    if not allowed_ids:
        raise ValueError("No completed course materials are available to your account.")
    course_id = arguments.get("course_id")
    if course_id:
        allowed_ids = {
            item["document_id"] for item in get_all_documents()
            if item.get("document_id") in allowed_ids
            and item.get("status") == "completed"
            and str(item.get("course_id", "")) == course_id
        }
        if not allowed_ids:
            raise ValueError("No accessible completed materials were found for that course.")
    chunks = retrieve_relevant_chunks(
        question=arguments["query"].strip(), top_k=5, allowed_document_ids=allowed_ids
    )
    return {
        "tool": tool_name,
        "success": True,
        "result_count": len(chunks),
        "results": [{
            "document_id": item.get("document_id"),
            "filename": item.get("filename"),
            "chunk_id": item.get("chunk_id"),
            "content": item.get("content"),
            "page_number": item.get("page_number"),
            "source_location": item.get("source_location"),
        } for item in chunks],
    }

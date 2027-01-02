"""Central prompt orchestrator shared by normal chat and document RAG."""

from app.prompts.course_prompt_configs import DEFAULT_COURSE_ID, get_course_prompt_config
from app.prompts.role_system_prompts import SYSTEM_PROMPTS
from app.prompts.user_prompt_templates import USER_PROMPT_TEMPLATE


def select_icl_examples(
    question: str,
    course_id: str = DEFAULT_COURSE_ID,
    limit: int = 2,
) -> str:
    """Select topic-matched examples from the selected course library."""
    config = get_course_prompt_config(course_id)
    normalized_question = (question or "").lower()
    matches = [
        example
        for topic, example in config["examples"].items()
        if topic in normalized_question
    ]
    if not matches:
        matches = list(config["examples"].values())[:1]
    return "\n\n".join(matches[:max(1, min(limit, 3))])


def build_course_prompt(
    question: str,
    prompt_mode: str = "zero_shot",
    conversation_history: str = "",
    learning_context: str = "",
    difficulty: str = "beginner",
    user_role: str = "learner",
    course_id: str = DEFAULT_COURSE_ID,
    reasoning_mode: bool = False,
) -> str:
    """Combine authenticated role instructions and course-specific settings."""
    mode = (prompt_mode or "zero_shot").strip().lower()
    if mode not in {"zero_shot", "one_shot", "few_shot"}:
        raise ValueError("prompt_mode must be zero_shot, one_shot or few_shot.")

    role = (user_role or "").strip().lower()
    if role not in SYSTEM_PROMPTS:
        raise ValueError("Authenticated user role is missing or unsupported.")

    config = get_course_prompt_config(course_id)
    examples = "No examples supplied. Answer using the instructions and available context."
    if mode == "one_shot":
        examples = select_icl_examples(question, course_id, limit=1)
    elif mode == "few_shot":
        examples = select_icl_examples(question, course_id, limit=2)

    reasoning_instruction = (
        "Show a concise, numbered explanation of the solution approach and key steps. "
        "Do not reveal hidden chain-of-thought."
        if reasoning_mode
        else "Provide a direct explanation with only the necessary steps."
    )
    user_prompt = USER_PROMPT_TEMPLATE.format(
        course_name=config["display_name"],
        difficulty=difficulty,
        prompt_mode=mode,
        reasoning_instruction=reasoning_instruction,
        course_instructions=config["domain_instructions"],
        examples=examples,
        conversation_history=conversation_history or "No previous conversation.",
        learning_context=learning_context or "No course material was retrieved.",
        question=(question or "").strip(),
    )
    return (
        f"SYSTEM INSTRUCTIONS:\n{SYSTEM_PROMPTS[role].strip()}\n\n"
        f"COURSE AND USER PROMPT:\n{user_prompt.strip()}"
    )


def build_dsa_prompt(
    question: str,
    prompt_mode: str = "zero_shot",
    conversation_history: str = "",
    learning_context: str = "",
    difficulty: str = "beginner",
    user_role: str = "learner",
    use_icl_selection: bool = True,
    reasoning_mode: bool = False,
) -> str:
    """Backward-compatible DSA entry point used by existing chat and RAG services."""
    if use_icl_selection:
        return build_course_prompt(
            question=question,
            prompt_mode=prompt_mode,
            conversation_history=conversation_history,
            learning_context=learning_context,
            difficulty=difficulty,
            user_role=user_role,
            course_id=DEFAULT_COURSE_ID,
            reasoning_mode=reasoning_mode,
        )

    # Compatibility mode: use stable examples in library order instead of
    # selecting examples by matching the student's question topic.
    config = get_course_prompt_config(DEFAULT_COURSE_ID)
    mode = (prompt_mode or "zero_shot").strip().lower()
    if mode not in {"zero_shot", "one_shot", "few_shot"}:
        raise ValueError("prompt_mode must be zero_shot, one_shot or few_shot.")
    examples = "No examples supplied. Answer using the instructions and available context."
    if mode == "one_shot":
        examples = next(iter(config["examples"].values()))
    elif mode == "few_shot":
        examples = "\n\n".join(list(config["examples"].values())[:2])

    role = (user_role or "learner").strip().lower()
    if role not in SYSTEM_PROMPTS:
        raise ValueError("Authenticated user role is missing or unsupported.")
    reasoning_instruction = (
        "Show a concise, numbered explanation of the solution approach and key steps. "
        "Do not reveal hidden chain-of-thought."
        if reasoning_mode else "Provide a direct explanation with only the necessary steps."
    )
    user_prompt = USER_PROMPT_TEMPLATE.format(
        course_name=config["display_name"],
        difficulty=difficulty,
        prompt_mode=mode,
        reasoning_instruction=reasoning_instruction,
        course_instructions=config["domain_instructions"],
        examples=examples,
        conversation_history=conversation_history or "No previous conversation.",
        learning_context=learning_context or "No course material was retrieved.",
        question=(question or "").strip(),
    )
    return (
        f"SYSTEM INSTRUCTIONS:\n{SYSTEM_PROMPTS[role].strip()}\n\n"
        f"COURSE AND USER PROMPT:\n{user_prompt.strip()}"
    )

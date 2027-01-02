from typing import Optional, Any, Literal
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    user_id: str
    conversation_id: Optional[str] = None
    question: str = Field(..., min_length=1, description="Question for the AI Tutor. Example: Explain binary search in Java and analyse its time complexity.", examples=["Explain binary search in Java and analyse its time complexity."])
    course_id: str = Field(..., min_length=1, max_length=100, description="ID of an active registered course. Admins can access all courses, instructors only their assigned courses and learners only courses in which they are enrolled.", examples=["DSA"])
    enable_llm_judge: bool = Field(
        default=False,
        description="Set true to request an advisory second-model quality review. This does not replace instructor verification.",
        examples=[False, True],
    )
    reasoning_mode: bool = Field(default=False, description="Set true to request concise visible solution steps. Hidden chain-of-thought is never returned.", examples=[False, True])
    response_format: Literal["text", "json"] = Field(
        default="text",
        description="Choose text for a readable tutor answer or json for a validated structured JSON answer. The answer field remains a JSON string; clients should render Markdown when displaying text responses.",
        examples=["text", "json"],
    )
    prompt_mode: Literal["zero_shot", "one_shot", "few_shot"] = Field(
        default="zero_shot",
        description="zero_shot: no inserted examples; one_shot: one course-matched example; few_shot: multiple course-matched examples.",
        examples=["zero_shot", "one_shot", "few_shot"],
    )



class UsageDetails(BaseModel):
    model: str
    input_tokens: int
    output_tokens: int
    thoughts_tokens: int
    tool_use_prompt_tokens: int
    total_tokens: int
    input_cost_usd: float
    output_cost_usd: float
    total_cost_usd: float



class ChatResponse(BaseModel):
    success: bool
    conversation_id: str
    question: str
    answer: str
    usage: UsageDetails
    structured_output: Optional[dict[str, Any]] = None
    evaluation: Optional[dict[str, Any]] = None

class ToolExecutionRequest(BaseModel):
    """Explicit allowlisted tool request; identity always comes from the access token."""
    tool_name: str = Field(..., min_length=1, max_length=80)
    arguments: dict[str, Any] = Field(default_factory=dict)

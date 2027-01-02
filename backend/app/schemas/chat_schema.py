from typing import Optional, Any
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    user_id: str
    conversation_id: Optional[str] = None
    question: str = Field(..., min_length=1)
    course_id: str = Field(..., min_length=1, max_length=100, description="ID of an active registered course. Admins can access all courses, instructors only their assigned courses and learners only courses in which they are enrolled.")
    enable_llm_judge: bool = Field(
        default=False,
        description="Optionally request a second-model quality review. Instructor verification is still required."
    )
    reasoning_mode: bool = Field(default=False, description="Request concise visible solution steps without hidden chain-of-thought.")
    response_format: str = Field(
        default="text",
        pattern="^(text|json)$",
        description="Request a normal text answer or a validated structured JSON tutor answer."
    )
    prompt_mode: str = Field(
        default="zero_shot",
        pattern="^(zero_shot|one_shot|few_shot)$",
        description="Use zero_shot for no examples, one_shot for one example or few_shot for multiple course examples."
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

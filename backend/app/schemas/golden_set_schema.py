from typing import Literal
from pydantic import BaseModel, Field

class GoldenQuestionCreate(BaseModel):
    id: str = Field(..., min_length=3, max_length=40)
    topic: str = Field(..., min_length=1, max_length=100)
    question: str = Field(..., min_length=5, max_length=2000)
    expected_points: list[str] = Field(..., min_length=1, max_length=20)
    review_required: bool = True

class GoldenQuestionUpdate(BaseModel):
    topic: str | None = Field(default=None, min_length=1, max_length=100)
    question: str | None = Field(default=None, min_length=5, max_length=2000)
    expected_points: list[str] | None = Field(default=None, min_length=1, max_length=20)
    review_required: bool | None = None
    is_active: bool | None = None

class GoldenSetRunRequest(BaseModel):
    prompt_modes: list[Literal["zero_shot", "one_shot", "few_shot"]] = Field(default_factory=lambda: ["zero_shot", "one_shot", "few_shot"], min_length=1, max_length=3)
    question_ids: list[str] | None = Field(default=None, max_length=50)
    limit: int = Field(default=10, ge=1, le=50)


from typing import Literal
from pydantic import BaseModel, Field, model_validator


class QuizQuestionCreate(BaseModel):
    course_id: str = Field(..., min_length=1, max_length=100)
    topic: str = Field(..., min_length=2, max_length=160)
    question: str = Field(..., min_length=5, max_length=3000)
    options: list[str] = Field(..., min_length=2, max_length=6)
    correct_option_index: int = Field(..., ge=0, le=5)
    explanation: str = Field(default="", max_length=3000)
    difficulty: Literal["easy", "medium", "hard"] = Field(default="medium", description="Difficulty: easy, medium or hard.")

    @model_validator(mode="after")
    def validate_options(self):
        cleaned = [option.strip() for option in self.options]
        if any(not option for option in cleaned):
            raise ValueError("Quiz options cannot be empty.")
        if len({option.casefold() for option in cleaned}) != len(cleaned):
            raise ValueError("Quiz options must be unique.")
        if self.correct_option_index >= len(cleaned):
            raise ValueError("correct_option_index must refer to an existing option.")
        self.options = cleaned
        self.topic = self.topic.strip()
        self.question = self.question.strip()
        self.explanation = self.explanation.strip()
        return self


class QuizQuestionUpdate(BaseModel):
    topic: str | None = Field(default=None, min_length=2, max_length=160)
    question: str | None = Field(default=None, min_length=5, max_length=3000)
    options: list[str] | None = Field(default=None, min_length=2, max_length=6)
    correct_option_index: int | None = Field(default=None, ge=0, le=5)
    explanation: str | None = Field(default=None, max_length=3000)
    difficulty: Literal["easy", "medium", "hard"] | None = Field(default=None, description="Difficulty: easy, medium or hard.")
    is_active: bool | None = Field(default=None, description="true makes the question available; false hides it from learner quizzes.")


class QuizRetrievalRequest(BaseModel):
    course_id: str = Field(..., min_length=1, max_length=100)
    topic: str | None = Field(default=None, max_length=160)
    difficulty: Literal["easy", "medium", "hard"] | None = None
    count: int = Field(default=5, ge=1, le=30)


class QuizSubmissionRequest(BaseModel):
    course_id: str = Field(..., min_length=1, max_length=100)
    answers: dict[str, int] = Field(..., min_length=1, description="Map question_id to selected option index.")

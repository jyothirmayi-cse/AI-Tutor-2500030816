"""Validated JSON response contract for structured AI Tutor DSA answers."""

from pydantic import BaseModel, ConfigDict, Field


class DSAAnswer(BaseModel):
    """Strict JSON Schema-backed contract for a structured DSA explanation."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    concept: str = Field(min_length=1, max_length=300, description="Name of the DSA concept.")
    explanation: str = Field(min_length=1, max_length=5000, description="Student-friendly explanation.")
    java_example: str = Field(default="", max_length=10000, description="Optional Java example with generic identifiers.")
    complexity: str = Field(default="Not applicable", max_length=300, description="Relevant time and space complexity.")
    practice_question: str = Field(default="", max_length=1000, description="A related practice question.")

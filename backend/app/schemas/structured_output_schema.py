"""Course-neutral structured response contract for the AI Tutor."""
from pydantic import BaseModel, ConfigDict, Field

class TutorResponse(BaseModel):
    """Strict, extensible response contract independent of any one course."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    concept: str = Field(min_length=1, max_length=300, description="Concept or topic addressed.")
    explanation: str = Field(min_length=1, max_length=5000, description="Student-friendly explanation.")
    code_example: str = Field(default="", max_length=10000, description="Optional code example in the selected course language.")
    complexity: str = Field(default="Not applicable", max_length=300, description="Relevant complexity or quantitative analysis, when applicable.")
    practice_question: str = Field(default="", max_length=1000, description="A related practice or reflection question.")

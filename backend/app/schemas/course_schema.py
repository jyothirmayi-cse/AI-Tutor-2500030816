from pydantic import BaseModel, Field


class CourseCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=160)
    description: str = Field(default="", max_length=2000)
    instructor_id: str = Field(..., min_length=1)


class CourseUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    instructor_id: str | None = Field(default=None, min_length=1)
    is_active: bool | None = None


class CourseResponse(BaseModel):
    course_id: str
    title: str
    description: str = ""
    instructor_id: str
    enrolled_learner_ids: list[str] = []
    is_active: bool = True

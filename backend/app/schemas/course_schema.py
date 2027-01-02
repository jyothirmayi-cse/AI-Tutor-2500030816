from pydantic import BaseModel, Field


class CourseCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=160, description="Course title (3–160 characters).")
    description: str = Field(default="", max_length=2000, description="Optional course description (maximum 2000 characters).")
    instructor_id: str = Field(..., min_length=1, description="ID of an active instructor assigned by an administrator.")


class CourseUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    instructor_id: str | None = Field(default=None, min_length=1)
    is_active: bool | None = Field(default=None, description="true activates the course; false deactivates it.")


class CourseResponse(BaseModel):
    course_id: str
    title: str
    description: str = ""
    instructor_id: str
    enrolled_learner_ids: list[str] = []
    is_active: bool = True

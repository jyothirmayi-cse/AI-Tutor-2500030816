from pydantic import BaseModel, Field

class CourseCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=160, description="Course title (3–160 characters).")
    description: str = Field(default="", max_length=2000, description="Optional course description (maximum 2000 characters).")

class CourseInstructorAssignmentRequest(BaseModel):
    instructor_ids: list[str] = Field(..., min_length=1, description="IDs of active instructor accounts to assign to this course.")

class CourseUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = Field(default=None, description="true activates the course; false deactivates it.")

class CourseResponse(BaseModel):
    course_id: str
    title: str
    description: str = ""
    instructor_ids: list[str] = Field(default_factory=list)
    enrolled_learner_ids: list[str] = Field(default_factory=list)
    is_active: bool = True

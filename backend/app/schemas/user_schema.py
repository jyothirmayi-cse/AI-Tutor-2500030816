import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


Gender = Literal["Male", "Female", "Others"]
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class UserRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., min_length=3, max_length=100, description="Full name (3–100 characters).")
    gender: Gender = Field(..., description="Allowed values: Male, Female or Others.")
    location: str = Field(default="", max_length=150)
    email: str = Field(..., min_length=6, max_length=254, description="Valid email address (maximum 254 characters).")
    username: str = Field(..., min_length=3, max_length=50, description="Unique username (3–50 characters).")
    password: str = Field(..., min_length=8, max_length=128, description="Password (8–128 characters).")
    contact_number: str = Field(default="", max_length=20)
    role: Literal["learner"] = Field(default="learner", description="Public registration creates learner accounts only. Instructor and administrator accounts must be created by an administrator.")

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(EMAIL_PATTERN, value):
            raise ValueError("Enter a valid email address.")
        return value


class InstructorCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., min_length=3, max_length=100)
    gender: Gender
    location: str = Field(default="", max_length=150)
    email: str = Field(..., min_length=6, max_length=254, description="Valid email address (maximum 254 characters).")
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8, max_length=128)
    contact_number: str = Field(default="", max_length=20)


    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(EMAIL_PATTERN, value):
            raise ValueError("Enter a valid email address.")
        return value


class UserUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=3, max_length=100)
    gender: Gender | None = None
    location: str | None = Field(default=None, max_length=150)
    email: str | None = Field(default=None, min_length=6, max_length=254, description="Valid email address (maximum 254 characters), if supplied.")
    username: str | None = Field(default=None, min_length=3, max_length=50)
    contact_number: str | None = Field(default=None, max_length=20)
    role: Literal["admin", "instructor", "learner"] | None = None


    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip().lower()
        if not re.fullmatch(EMAIL_PATTERN, value):
            raise ValueError("Enter a valid email address.")
        return value


class UserStatusRequest(BaseModel):
    is_active: bool = Field(..., description="true activates the account; false deactivates it.")


class UserResponse(BaseModel):
    id: str
    full_name: str
    # Existing database records may contain legacy or differently-cased values.
    # Registration and profile updates remain constrained by the Gender Literal.
    gender: str
    location: str = ""
    email: str
    username: str
    contact_number: str = ""
    role: Literal["admin", "instructor", "learner"]
    is_active: bool


class UserLoginRequest(BaseModel):
    username: str
    password: str


class UserLoginResponse(BaseModel):
    success: bool
    message: str
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

from typing import Literal

from pydantic import BaseModel, Field


class UserRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=3, max_length=100)
    gender: str = ""
    location: str = ""
    email: str = Field(..., pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8)
    contact_number: str = ""


class UserUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=3, max_length=100)
    gender: str | None = None
    location: str | None = None
    email: str | None = Field(default=None, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    username: str | None = Field(default=None, min_length=3, max_length=50)
    contact_number: str | None = None
    role: Literal["admin", "instructor", "learner"] | None = None


class UserStatusRequest(BaseModel):
    is_active: bool


class UserResponse(BaseModel):
    id: str
    full_name: str
    gender: str = ""
    location: str = ""
    email: str
    username: str
    contact_number: str = ""
    role: str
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

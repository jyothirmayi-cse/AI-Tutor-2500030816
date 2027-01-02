from fastapi import APIRouter, HTTPException, status

from app.schemas.user_schema import UserLoginRequest, UserLoginResponse, UserRegisterRequest, UserResponse
from app.services import user_service
from app.controllers.auth_controller import login_user_controller

router = APIRouter(prefix="/auth")


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a learner account",
    description="Public endpoint. Creates a learner account only; the role is assigned by the server. Instructor and administrator accounts must be created by an administrator.",
    tags=["Public - Registration"],
)
def register_user(user_data: UserRegisterRequest):
    try:
        return user_service.register_user(user_data)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post(
    "/login",
    response_model=UserLoginResponse,
    summary="User login",
    description="Submit a username and password. On success, copy the JWT access token and use it as a Bearer token for protected endpoints.",
        tags=["Public - Authentication"])
def login_user(login_data: UserLoginRequest):
    return login_user_controller(login_data)

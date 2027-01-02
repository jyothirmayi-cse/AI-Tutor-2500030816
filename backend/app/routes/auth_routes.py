from fastapi import APIRouter

from app.schemas.user_schema import UserLoginRequest, UserLoginResponse
from app.controllers.auth_controller import login_user_controller

router = APIRouter(prefix="/auth")


@router.post(
    "/login",
    response_model=UserLoginResponse,
    summary="User login",
    description="Submit a username and password. On success, copy the JWT access token and use it as a Bearer token for protected endpoints.",,
        tags=["Public - Authentication"])
def login_user(login_data: UserLoginRequest):
    return login_user_controller(login_data)

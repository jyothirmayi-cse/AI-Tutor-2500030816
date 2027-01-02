from fastapi import APIRouter

from app.schemas.user_schema import UserLoginRequest, UserLoginResponse
from app.controllers.auth_controller import login_user_controller

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/login",
    response_model=UserLoginResponse,
    summary="User login",
    description="Validates credentials and returns a bearer access token and public user profile."
)
def login_user(login_data: UserLoginRequest):
    return login_user_controller(login_data)

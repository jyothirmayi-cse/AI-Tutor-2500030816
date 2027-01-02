import hmac

from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.core.security import get_current_admin, get_current_user
from app.core.config import settings
from app.schemas.user_schema import (
    UserRegisterRequest,
    InstructorCreateRequest,
    UserResponse,
    UserUpdateRequest,
    UserStatusRequest
)
from app.services import user_service

router = APIRouter(prefix="/users", tags=["Users"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a user", description="Register a learner, instructor or admin."
)
def register_user(
    user_data: UserRegisterRequest,
    privileged_registration_secret: str | None = Header(default=None, alias="X-Privileged-Registration-Secret"),
):
    try:
        if user_data.role != "learner":
            configured_secret = settings.PRIVILEGED_REGISTRATION_SECRET
            if len(configured_secret) < 32:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Privileged registration is not configured. Ask an administrator to create this account.",
                )
            if not privileged_registration_secret or not hmac.compare_digest(
                privileged_registration_secret, configured_secret
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="A valid privileged registration secret is required.",
                )
        return user_service.register_user(user_data)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post(
    "/instructors",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create instructor account (admin)",
    description="Creates an active instructor account. Admin access is required; public registration remains learner-only.",
)
def create_instructor(
    user_data: InstructorCreateRequest,
    _admin=Depends(get_current_admin),
):
    try:
        return user_service.create_instructor(user_data)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.get("/me", response_model=UserResponse, summary="Get current user", description="Returns the profile associated with the supplied Bearer access token.")
def get_my_profile(current_user=Depends(get_current_user)):
    return user_service.get_user(str(current_user["_id"]))


@router.get("/", response_model=list[UserResponse], summary="List users (admin)", description="Returns the registered users. Admin access is required.")
def list_users(_admin=Depends(get_current_admin)):
    return user_service.list_users()


@router.get("/{user_id}", response_model=UserResponse, summary="Get user (admin)", description="Provide the MongoDB user ID to retrieve that user's profile. Admin access is required.")
def get_user(user_id: str, _admin=Depends(get_current_admin)):
    try:
        return user_service.get_user(user_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.put("/{user_id}", response_model=UserResponse, summary="Update user (admin)", description="Provide the user ID and only the profile fields to change. Admin access is required.")
def update_user(
    user_id: str,
    update_data: UserUpdateRequest,
    _admin=Depends(get_current_admin)
):
    try:
        return user_service.update_user(user_id, update_data)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.patch("/{user_id}/status", response_model=UserResponse, summary="Activate/deactivate user", description="Set is_active to true or false for the specified user. Admin access is required.")
def update_user_status(
    user_id: str,
    request: UserStatusRequest,
    _admin=Depends(get_current_admin)
):
    try:
        return user_service.set_user_status(user_id, request.is_active)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.delete("/{user_id}", summary="Delete user (admin)", description="Permanently deletes the user identified by user_id. Admin access is required.")
def delete_user(user_id: str, _admin=Depends(get_current_admin)):
    try:
        return user_service.remove_user(user_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

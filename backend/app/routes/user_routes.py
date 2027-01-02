from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import get_current_admin, get_current_user
from app.schemas.user_schema import (
    UserRegisterRequest,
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
    summary="Register a learner"
)
def register_user(user_data: UserRegisterRequest):
    try:
        return user_service.register_user(user_data)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.get("/me", response_model=UserResponse, summary="Get current user")
def get_my_profile(current_user=Depends(get_current_user)):
    return user_service.get_user(str(current_user["_id"]))


@router.get("/", response_model=list[UserResponse], summary="List users (admin)")
def list_users(_admin=Depends(get_current_admin)):
    return user_service.list_users()


@router.get("/{user_id}", response_model=UserResponse, summary="Get user (admin)")
def get_user(user_id: str, _admin=Depends(get_current_admin)):
    try:
        return user_service.get_user(user_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.put("/{user_id}", response_model=UserResponse, summary="Update user (admin)")
def update_user(
    user_id: str,
    update_data: UserUpdateRequest,
    _admin=Depends(get_current_admin)
):
    try:
        return user_service.update_user(user_id, update_data)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.patch("/{user_id}/status", response_model=UserResponse, summary="Activate/deactivate user")
def update_user_status(
    user_id: str,
    request: UserStatusRequest,
    _admin=Depends(get_current_admin)
):
    try:
        return user_service.set_user_status(user_id, request.is_active)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.delete("/{user_id}", summary="Delete user (admin)")
def delete_user(user_id: str, _admin=Depends(get_current_admin)):
    try:
        return user_service.remove_user(user_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

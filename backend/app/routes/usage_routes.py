from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import get_current_admin, get_current_user
from app.controllers.usage_controller import (
    user_usage_controller,
    conversation_usage_controller,
    platform_usage_controller,
    document_rag_user_usage_controller,
    document_rag_conversation_usage_controller,
    document_rag_platform_summary_controller,
    document_rag_model_usage_controller,
)
from app.schemas.usage_schema import UsageRecordResponse, UsageSummaryResponse

router = APIRouter(prefix="/usage", tags=["Usage Analytics"])


def _check_user_access(user_id: str, current_user):
    if user_id != str(current_user["_id"]) and current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot access another user's usage."
        )


@router.get("/user/{user_id}", response_model=list[UsageRecordResponse])
def get_user_usage_api(user_id: str, current_user=Depends(get_current_user)):
    _check_user_access(user_id, current_user)
    return user_usage_controller(user_id)


@router.get("/conversation/{conversation_id}", response_model=list[UsageRecordResponse])
def get_conversation_usage_api(
    conversation_id: str,
    _admin=Depends(get_current_admin)
):
    return conversation_usage_controller(conversation_id)


@router.get("/summary", response_model=UsageSummaryResponse)
def get_platform_usage_api(_admin=Depends(get_current_admin)):
    return platform_usage_controller()


@router.get("/document-rag/user/{user_id}", response_model=list[UsageRecordResponse])
def get_document_rag_user_usage_api(
    user_id: str,
    current_user=Depends(get_current_user)
):
    _check_user_access(user_id, current_user)
    return document_rag_user_usage_controller(user_id)


@router.get("/document-rag/conversation/{conversation_id}", response_model=list[UsageRecordResponse])
def get_document_rag_conversation_usage_api(
    conversation_id: str,
    _admin=Depends(get_current_admin)
):
    try:
        return document_rag_conversation_usage_controller(conversation_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/document-rag/summary", response_model=UsageSummaryResponse)
def get_document_rag_platform_summary_api(_admin=Depends(get_current_admin)):
    return document_rag_platform_summary_controller()


@router.get("/document-rag/models")
def get_document_rag_model_usage_api(_admin=Depends(get_current_admin)):
    return document_rag_model_usage_controller()

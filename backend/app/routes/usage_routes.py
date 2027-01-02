
from fastapi import APIRouter, HTTPException

from app.controllers.usage_controller import (
    user_usage_controller,
    conversation_usage_controller,
    platform_usage_controller,
    document_rag_user_usage_controller,
    document_rag_conversation_usage_controller,
    document_rag_platform_summary_controller,
    document_rag_model_usage_controller,
)

from app.schemas.usage_schema import (
    UsageRecordResponse,
    UsageSummaryResponse,
)


router = APIRouter(
    prefix="/usage",
    tags=["Usage Analytics"]
)


# ============================================================
# 1. NORMAL USER USAGE
# ============================================================

@router.get(
    "/user/{user_id}",
    response_model=list[UsageRecordResponse],
    summary="Get learner usage",
    description=(
        "Retrieve token usage and estimated API costs "
        "for a learner across normal chat and Document RAG."
    )
)
def get_user_usage_api(user_id: str):

    try:
        return user_usage_controller(user_id)

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve learner usage"
        )


# ============================================================
# 2. NORMAL CONVERSATION USAGE
# ============================================================

@router.get(
    "/conversation/{conversation_id}",
    response_model=list[UsageRecordResponse],
    summary="Get conversation usage",
    description=(
        "Retrieve token usage and estimated API costs "
        "for a conversation."
    )
)
def get_conversation_usage_api(conversation_id: str):

    try:
        return conversation_usage_controller(
            conversation_id
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve conversation usage"
        )


# ============================================================
# 3. NORMAL PLATFORM USAGE SUMMARY
# ============================================================

@router.get(
    "/summary",
    response_model=UsageSummaryResponse,
    summary="Get platform usage summary",
    description=(
        "Retrieve overall API requests, token consumption "
        "and estimated costs."
    )
)
def get_platform_usage_api():

    try:
        return platform_usage_controller()

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve platform usage summary"
        )


# ============================================================
# 4. DOCUMENT RAG USER USAGE
# ============================================================

@router.get(
    "/document-rag/user/{user_id}",
    response_model=list[UsageRecordResponse],
    summary="Get learner Document RAG usage",
    description=(
        "Retrieve token consumption and estimated API costs "
        "for a learner's Document RAG conversations only."
    )
)
def get_document_rag_user_usage_api(user_id: str):

    try:
        return document_rag_user_usage_controller(
            user_id
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve Document RAG user usage"
        )


# ============================================================
# 5. DOCUMENT RAG CONVERSATION USAGE
# ============================================================

@router.get(
    "/document-rag/conversation/{conversation_id}",
    response_model=list[UsageRecordResponse],
    summary="Get Document RAG conversation usage",
    description=(
        "Retrieve token consumption and estimated API costs "
        "for one Document RAG conversation."
    )
)
def get_document_rag_conversation_usage_api(
    conversation_id: str
):

    try:
        return document_rag_conversation_usage_controller(
            conversation_id
        )

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve Document RAG conversation usage"
        )


# ============================================================
# 6. DOCUMENT RAG PLATFORM SUMMARY
# ============================================================

@router.get(
    "/document-rag/summary",
    response_model=UsageSummaryResponse,
    summary="Get Document RAG usage summary",
    description=(
        "Retrieve aggregate Document RAG requests, "
        "token consumption and estimated API costs."
    )
)
def get_document_rag_platform_summary_api():

    try:
        return document_rag_platform_summary_controller()

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve Document RAG usage summary"
        )


# ============================================================
# 7. DOCUMENT RAG MODEL-WISE USAGE
# ============================================================

@router.get(
    "/document-rag/models",
    summary="Get Document RAG model-wise usage",
    description=(
        "Retrieve Document RAG token consumption, request "
        "counts and estimated costs grouped by LLM model."
    )
)
def get_document_rag_model_usage_api():

    try:
        return document_rag_model_usage_controller()

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except Exception as error:
        import traceback
        traceback.print_exc()

        raise HTTPException(
            status_code=500,
            detail=str(error)
        ) from error

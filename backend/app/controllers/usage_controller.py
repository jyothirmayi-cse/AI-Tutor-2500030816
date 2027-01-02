
from app.services.usage_service import (
    get_user_usage,
    get_conversation_usage,
    get_platform_usage_summary,
    get_document_rag_user_usage,
    get_document_rag_conversation_usage,
    get_document_rag_platform_summary,
    get_document_rag_model_usage,
)


# ============================================================
# 1. NORMAL USER USAGE
# ============================================================

def user_usage_controller(user_id: str):

    try:
        return get_user_usage(user_id)

    except Exception as error:
        raise Exception(
            f"Unable to retrieve user usage: {str(error)}"
        ) from error


# ============================================================
# 2. NORMAL CONVERSATION USAGE
# ============================================================

def conversation_usage_controller(conversation_id: str):

    try:
        return get_conversation_usage(
            conversation_id
        )

    except Exception as error:
        raise Exception(
            f"Unable to retrieve conversation usage: {str(error)}"
        ) from error


# ============================================================
# 3. NORMAL PLATFORM USAGE SUMMARY
# ============================================================

def platform_usage_controller():

    try:
        return get_platform_usage_summary()

    except Exception as error:
        raise Exception(
            f"Unable to retrieve platform usage: {str(error)}"
        ) from error


# ============================================================
# 4. DOCUMENT RAG USER USAGE
# ============================================================

def document_rag_user_usage_controller(
    user_id: str
):
    """
    Retrieves usage records for one user's Document RAG
    conversations only.
    """

    try:
        return get_document_rag_user_usage(
            user_id
        )

    except Exception as error:
        raise Exception(
            f"Unable to retrieve Document RAG user usage: {str(error)}"
        ) from error


# ============================================================
# 5. DOCUMENT RAG CONVERSATION USAGE
# ============================================================

def document_rag_conversation_usage_controller(
    conversation_id: str
):
    """
    Retrieves usage records for one Document RAG conversation.
    """

    try:
        return get_document_rag_conversation_usage(
            conversation_id
        )

    except ValueError:
        raise

    except Exception as error:
        raise Exception(
            f"Unable to retrieve Document RAG conversation usage: {str(error)}"
        ) from error


# ============================================================
# 6. DOCUMENT RAG PLATFORM SUMMARY
# ============================================================

def document_rag_platform_summary_controller():
    """
    Retrieves aggregate Document RAG token usage and costs.
    """

    try:
        return get_document_rag_platform_summary()

    except Exception as error:
        raise Exception(
            f"Unable to retrieve Document RAG usage summary: {str(error)}"
        ) from error


# ============================================================
# 7. DOCUMENT RAG MODEL-WISE USAGE
# ============================================================

def document_rag_model_usage_controller():
    """
    Retrieves Document RAG usage grouped by model.
    """

    try:
        return get_document_rag_model_usage()

    except Exception as error:
        raise Exception(
            f"Unable to retrieve Document RAG model usage: {str(error)}"
        ) from error

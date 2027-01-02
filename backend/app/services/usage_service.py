
from app.repositories import usage_repository


# ============================================================
# 1. GET USAGE RECORDS FOR A LEARNER
# ============================================================

def get_user_usage(user_id: str):

    if not user_id or not user_id.strip():
        raise ValueError("User ID is required.")

    return usage_repository.get_usage_by_user(
        user_id
    )


# ============================================================
# 2. GET USAGE RECORDS FOR A CONVERSATION
# ============================================================

def get_conversation_usage(conversation_id: str):

    if not conversation_id or not conversation_id.strip():
        raise ValueError("Conversation ID is required.")

    return usage_repository.get_usage_by_conversation(
        conversation_id
    )


# ============================================================
# 3. GET OVERALL PLATFORM USAGE SUMMARY
# ============================================================

def get_platform_usage_summary():

    return usage_repository.get_total_usage_summary()


# ============================================================
# 4. GET DOCUMENT RAG USAGE FOR A LEARNER
# ============================================================

def get_document_rag_user_usage(user_id: str):
    """
    Retrieves usage records belonging only to the
    specified user's Document RAG conversations.
    """

    if not user_id or not user_id.strip():
        raise ValueError("User ID is required.")

    return usage_repository.get_document_rag_usage_records(
        user_id=user_id
    )


# ============================================================
# 5. GET DOCUMENT RAG USAGE FOR A CONVERSATION
# ============================================================

def get_document_rag_conversation_usage(
    conversation_id: str
):
    """
    Retrieves usage records for one Document RAG conversation.
    """

    if not conversation_id or not conversation_id.strip():
        raise ValueError("Conversation ID is required.")

    records = (
        usage_repository.get_document_rag_usage_by_conversation(
            conversation_id
        )
    )

    if records is None:
        raise ValueError(
            "Document RAG conversation not found."
        )

    return records


# ============================================================
# 6. GET OVERALL DOCUMENT RAG USAGE SUMMARY
# ============================================================

def get_document_rag_platform_summary():
    """
    Returns aggregate token consumption and estimated
    API costs for all Document RAG conversations.
    """

    return usage_repository.get_document_rag_usage_summary()


# ============================================================
# 7. GET MODEL-WISE DOCUMENT RAG USAGE
# ============================================================

def get_document_rag_model_usage():
    """
    Returns token consumption and estimated API costs
    grouped by LLM model.
    """

    return usage_repository.get_document_rag_model_usage()

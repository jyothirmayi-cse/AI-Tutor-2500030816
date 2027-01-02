
# ============================================================
# 1. IMPORT REQUIRED MODULES
# ============================================================

from datetime import datetime, timezone


# ============================================================
# 2. CREATE MESSAGE DOCUMENT
# ============================================================

def create_message_document(
    conversation_id: str,
    user_id: str,
    role: str,
    content: str,
    message_type: str = "chat",
    document_ids: list = None,
    sources: list = None,
    status: str = "completed",
    error_message: str = None
):
    """
    Creates a MongoDB message document.

    Supported roles:
        1. user
        2. assistant

    Supported message types:
        1. chat
        2. document_rag

    Args:
        conversation_id: Associated conversation ID.
        user_id: MongoDB user ID.
        role: Message sender role.
        content: Message text.
        message_type: Chat or Document RAG.
        document_ids: Related uploaded document IDs.
        sources: Retrieved document source information.
        status: Message processing status.
        error_message: Error details if processing fails.

    Returns:
        Dictionary containing message information.
    """

    if role not in {"user", "assistant"}:
        raise ValueError(
            "Message role must be user or assistant."
        )

    if message_type not in {"chat", "document_rag"}:
        raise ValueError(
            "Unsupported message type."
        )

    message_document = {

        "conversation_id": conversation_id,

        "user_id": user_id,

        "role": role,

        "content": content,

        "message_type": message_type,

        "created_at": datetime.now(timezone.utc),

        "status": status
    }

    # Add document references for Document RAG messages.
    if document_ids is not None:

        message_document["document_ids"] = document_ids

    # Store retrieved source information with assistant answers.
    if sources is not None:

        message_document["sources"] = sources

    # Store error information when message processing fails.
    if error_message:

        message_document["error_message"] = error_message

    return message_document

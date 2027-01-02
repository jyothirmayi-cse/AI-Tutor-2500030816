
# ============================================================
# 1. IMPORT REQUIRED MODULES
# ============================================================

from datetime import datetime, timezone


# ============================================================
# 2. CREATE CONVERSATION DOCUMENT
# ============================================================

def create_conversation_document(
    user_id: str,
    title: str,
    conversation_type: str = "chat"
):
    """
    Creates a MongoDB conversation document.

    Supported conversation types:
        1. chat
        2. document_rag

    The default conversation type is chat to preserve
    compatibility with the existing AI Tutor chat service.

    Args:
        user_id: MongoDB user ID.
        title: Conversation title.
        conversation_type: Type of conversation.

    Returns:
        Dictionary containing conversation metadata.
    """

    if conversation_type not in {
        "chat",
        "document_rag"
    }:
        raise ValueError(
            "Unsupported conversation type."
        )

    current_time = datetime.now(timezone.utc)

    conversation_document = {

        "user_id": user_id,

        "title": title,

        "conversation_type": conversation_type,

        "created_at": current_time,

        "updated_at": current_time
    }

    return conversation_document


# ============================================================
# 1. IMPORT REQUIRED MODULES
# ============================================================

import logging

from datetime import datetime
from bson import ObjectId

from app.repositories.conversation_repository import (
    get_user_conversations,
    find_conversation_by_id,
)

from app.repositories.message_repository import (
    get_conversation_messages,
)


logger = logging.getLogger(__name__)


# ============================================================
# 2. MONGODB VALUE SERIALIZATION
# ============================================================

def _serialize_value(value):
    """
    Converts MongoDB values into JSON-compatible values.
    """

    if isinstance(value, ObjectId):
        return str(value)

    if isinstance(value, datetime):
        return value.isoformat()

    if isinstance(value, dict):
        return {
            key: _serialize_value(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [
            _serialize_value(item)
            for item in value
        ]

    return value


# ============================================================
# 3. GET USER DOCUMENT RAG CONVERSATIONS
# ============================================================

def get_document_rag_conversations(user_id: str):
    """
    Retrieves only Document RAG conversations belonging
    to the specified user.
    """

    if not user_id or not user_id.strip():
        raise ValueError("User ID is required.")

    conversations = get_user_conversations(
        user_id=user_id,
        conversation_type="document_rag"
    )

    conversation_list = []

    for conversation in conversations:

        conversation_data = {
            "conversation_id": str(conversation["_id"]),
            "user_id": conversation["user_id"],
            "title": conversation.get("title", ""),
            "conversation_type": conversation.get(
                "conversation_type",
                "document_rag"
            ),
            "created_at": conversation.get("created_at"),
            "updated_at": conversation.get("updated_at"),
        }

        conversation_list.append(
            _serialize_value(conversation_data)
        )

    return {
        "success": True,
        "total_conversations": len(conversation_list),
        "conversations": conversation_list
    }


# ============================================================
# 4. GET MESSAGES FROM DOCUMENT RAG CONVERSATION
# ============================================================

def get_document_rag_conversation_messages(
    conversation_id: str,
    user_id: str
):
    """
    Retrieves messages belonging to a particular
    Document RAG conversation.

    Validates:
        1. Conversation exists.
        2. Conversation belongs to the requested user.
        3. Conversation is a Document RAG conversation.
    """

    if not conversation_id:
        raise ValueError("Conversation ID is required.")

    if not user_id or not user_id.strip():
        raise ValueError("User ID is required.")

    conversation = find_conversation_by_id(
        conversation_id
    )

    if not conversation:
        raise ValueError("Conversation not found.")

    if conversation.get("user_id") != user_id:
        raise ValueError(
            "Conversation does not belong to this user."
        )

    if conversation.get("conversation_type") != "document_rag":
        raise ValueError(
            "The requested conversation is not a Document RAG conversation."
        )

    messages = get_conversation_messages(
        conversation_id
    )

    message_list = []

    for message in messages:

        # Return only Document RAG messages.
        if message.get("message_type") != "document_rag":
            continue

        message_data = {
            "message_id": str(message["_id"]),
            "conversation_id": message["conversation_id"],
            "user_id": message["user_id"],
            "role": message["role"],
            "content": message["content"],
            "message_type": message.get("message_type"),
            "created_at": message.get("created_at"),
            "status": message.get("status", "completed"),
            "document_ids": message.get("document_ids", []),
            "sources": message.get("sources", []),
        }

        if message.get("error_message"):
            message_data["error_message"] = (
                message["error_message"]
            )

        message_list.append(
            _serialize_value(message_data)
        )

    return {
        "success": True,
        "conversation_id": conversation_id,
        "total_messages": len(message_list),
        "messages": message_list
    }

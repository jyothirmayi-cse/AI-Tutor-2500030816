
# ============================================================
# 1. IMPORT REQUIRED MODULES
# ============================================================

from app.core.database import database


# ============================================================
# 2. MONGODB MESSAGE COLLECTION
# ============================================================

messages_collection = database["messages"]


# ============================================================
# 3. CREATE MESSAGE
# ============================================================

def create_message(message_data: dict):
    """
    Inserts a message into MongoDB.

    Returns:
        Newly generated message ID as a string.
    """

    result = messages_collection.insert_one(
        message_data
    )

    return str(result.inserted_id)


# ============================================================
# 4. GET CONVERSATION MESSAGES
# ============================================================

def get_conversation_messages(conversation_id: str):
    """
    Retrieves all messages belonging to a conversation.

    Messages are returned in chronological order.
    """

    return list(
        messages_collection.find(
            {
                "conversation_id": conversation_id
            }
        ).sort(
            "created_at",
            1
        )
    )


# ============================================================
# 5. UPDATE MESSAGE STATUS
# ============================================================

def update_message_status(
    message_id: str,
    status: str,
    error_message: str = None
):
    """
    Updates the processing status of a message.

    Used by Document RAG to record whether a submitted
    question was successfully answered or failed.
    """

    from bson import ObjectId
    from bson.errors import InvalidId

    try:

        object_id = ObjectId(message_id)

    except (InvalidId, TypeError):

        return False

    update_data = {
        "status": status
    }

    if error_message:

        update_data["error_message"] = error_message

    result = messages_collection.update_one(
        {"_id": object_id},
        {"$set": update_data}
    )

    return (
        result.modified_count > 0
        or result.matched_count > 0
    )


# ============================================================
# 6. GET MESSAGE BY ID
# ============================================================

def get_message_by_id(message_id: str):
    """
    Retrieves one message using its MongoDB ObjectId.
    """

    from bson import ObjectId
    from bson.errors import InvalidId

    try:

        object_id = ObjectId(message_id)

    except (InvalidId, TypeError):

        return None

    return messages_collection.find_one(
        {"_id": object_id}
    )


# ============================================================
# 7. DELETE CONVERSATION MESSAGES
# ============================================================

def delete_conversation_messages(conversation_id: str):
    """
    Deletes all messages associated with a conversation.

    This function can be used when implementing conversation
    deletion functionality.
    """

    result = messages_collection.delete_many(
        {
            "conversation_id": conversation_id
        }
    )

    return result.deleted_count

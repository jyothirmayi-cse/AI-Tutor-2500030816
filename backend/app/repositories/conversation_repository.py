
# ============================================================
# 1. IMPORT REQUIRED MODULES
# ============================================================

from bson import ObjectId
from bson.errors import InvalidId

from app.core.database import database


# ============================================================
# 2. MONGODB CONVERSATION COLLECTION
# ============================================================

conversations_collection = database["conversations"]


# ============================================================
# 3. CREATE CONVERSATION
# ============================================================

def create_conversation(conversation_data: dict):
    """
    Inserts a new conversation into MongoDB.

    Returns:
        Newly generated conversation ID as a string.
    """

    result = conversations_collection.insert_one(
        conversation_data
    )

    return str(result.inserted_id)


# ============================================================
# 4. FIND CONVERSATION BY ID
# ============================================================

def find_conversation_by_id(conversation_id: str):
    """
    Retrieves a conversation using its MongoDB ObjectId.

    Returns:
        Conversation document if found, otherwise None.
    """

    try:

        object_id = ObjectId(conversation_id)

    except (InvalidId, TypeError):

        return None

    return conversations_collection.find_one(
        {"_id": object_id}
    )


# ============================================================
# 5. UPDATE CONVERSATION
# ============================================================

def update_conversation(
    conversation_id: str,
    update_data: dict
):
    """
    Updates conversation metadata.

    Used primarily to update the last activity timestamp.
    """

    try:

        object_id = ObjectId(conversation_id)

    except (InvalidId, TypeError):

        return False

    result = conversations_collection.update_one(
        {"_id": object_id},
        {"$set": update_data}
    )

    return result.matched_count > 0


# ============================================================
# 6. GET USER CONVERSATIONS
# ============================================================

def get_user_conversations(
    user_id: str,
    conversation_type: str = None
):
    """
    Retrieves conversations belonging to a particular user.

    Optionally filters conversations by type:
        chat or document_rag.
    """

    query = {
        "user_id": user_id
    }

    if conversation_type:

        query["conversation_type"] = conversation_type

    return list(
        conversations_collection.find(
            query
        ).sort(
            "updated_at",
            -1
        )
    )


# ============================================================
# 7. DELETE CONVERSATION
# ============================================================

def delete_conversation(conversation_id: str):
    """
    Deletes a conversation document from MongoDB.

    Message deletion should be handled separately by the
    conversation-management service if required.
    """

    try:

        object_id = ObjectId(conversation_id)

    except (InvalidId, TypeError):

        return False

    result = conversations_collection.delete_one(
        {"_id": object_id}
    )

    return result.deleted_count > 0

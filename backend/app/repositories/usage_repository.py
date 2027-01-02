
from bson import ObjectId
from bson.errors import InvalidId

from app.core.database import database


usage_collection = database["usage_records"]
conversations_collection = database["conversations"]


# ============================================================
# 1. INSERT A USAGE RECORD
# ============================================================

def create_usage_record(usage_document):
    result = usage_collection.insert_one(
        usage_document
    )

    return str(result.inserted_id)


# ============================================================
# 2. GET USAGE RECORDS FOR A LEARNER
# ============================================================

def get_usage_by_user(user_id: str):

    return list(
        usage_collection.find(
            {"user_id": user_id},
            {"_id": 0}
        ).sort("created_at", -1)
    )


# ============================================================
# 3. GET USAGE RECORDS FOR A CONVERSATION
# ============================================================

def get_usage_by_conversation(conversation_id: str):

    return list(
        usage_collection.find(
            {"conversation_id": conversation_id},
            {"_id": 0}
        ).sort("created_at", -1)
    )


# ============================================================
# 4. GET OVERALL PLATFORM USAGE SUMMARY
# ============================================================

def get_total_usage_summary():

    pipeline = [
        {
            "$group": {
                "_id": None,
                "total_requests": {"$sum": 1},
                "total_input_tokens": {"$sum": "$input_tokens"},
                "total_output_tokens": {"$sum": "$output_tokens"},
                "total_thoughts_tokens": {"$sum": "$thoughts_tokens"},
                "total_tokens": {"$sum": "$total_tokens"},
                "total_input_cost_usd": {"$sum": "$input_cost_usd"},
                "total_output_cost_usd": {"$sum": "$output_cost_usd"},
                "total_cost_usd": {"$sum": "$total_cost_usd"}
            }
        }
    ]

    result = list(
        usage_collection.aggregate(pipeline)
    )

    if not result:
        return _empty_usage_summary()

    summary = result[0]
    summary.pop("_id", None)

    return _round_usage_costs(summary)


# ============================================================
# 5. EMPTY USAGE SUMMARY
# ============================================================

def _empty_usage_summary():

    return {
        "total_requests": 0,
        "total_input_tokens": 0,
        "total_output_tokens": 0,
        "total_thoughts_tokens": 0,
        "total_tokens": 0,
        "total_input_cost_usd": 0.0,
        "total_output_cost_usd": 0.0,
        "total_cost_usd": 0.0
    }


# ============================================================
# 6. ROUND USAGE COST VALUES
# ============================================================

def _round_usage_costs(summary):

    for field in [
        "total_input_cost_usd",
        "total_output_cost_usd",
        "total_cost_usd"
    ]:

        summary[field] = round(
            float(summary.get(field, 0.0) or 0.0),
            8
        )

    return summary


# ============================================================
# 7. GET DOCUMENT RAG CONVERSATION IDS
# ============================================================

def get_document_rag_conversation_ids(
    user_id: str = None
):
    """
    Retrieves conversation IDs belonging to Document RAG.

    Optionally restricts the lookup to one user.
    """

    query = {
        "conversation_type": "document_rag"
    }

    if user_id:
        query["user_id"] = user_id

    conversations = conversations_collection.find(
        query,
        {"_id": 1}
    )

    return [
        str(conversation["_id"])
        for conversation in conversations
    ]


# ============================================================
# 8. GET DOCUMENT RAG USAGE RECORDS
# ============================================================

def get_document_rag_usage_records(
    user_id: str = None
):
    """
    Retrieves usage records associated only with
    Document RAG conversations.
    """

    conversation_ids = get_document_rag_conversation_ids(
        user_id=user_id
    )

    if not conversation_ids:
        return []

    query = {
        "conversation_id": {
            "$in": conversation_ids
        }
    }

    if user_id:
        query["user_id"] = user_id

    return list(
        usage_collection.find(
            query,
            {"_id": 0}
        ).sort("created_at", -1)
    )


# ============================================================
# 9. GET DOCUMENT RAG USAGE FOR ONE CONVERSATION
# ============================================================

def get_document_rag_usage_by_conversation(
    conversation_id: str
):
    """
    Retrieves usage records only if the supplied conversation
    is a Document RAG conversation.
    """

    try:
        object_id = ObjectId(conversation_id)
    except (InvalidId, TypeError):
        return None

    conversation = conversations_collection.find_one(
        {
            "_id": object_id,
            "conversation_type": "document_rag"
        }
    )

    if not conversation:
        return None

    return get_usage_by_conversation(conversation_id)

# ============================================================
# 10. GENERATE DOCUMENT RAG USAGE SUMMARY
# ============================================================

def get_document_rag_usage_summary():

    records = get_document_rag_usage_records()

    summary = _empty_usage_summary()

    for record in records:

        summary["total_requests"] += 1

        summary["total_input_tokens"] += (
            record.get("input_tokens", 0) or 0
        )

        summary["total_output_tokens"] += (
            record.get("output_tokens", 0) or 0
        )

        summary["total_thoughts_tokens"] += (
            record.get("thoughts_tokens", 0) or 0
        )

        summary["total_tokens"] += (
            record.get("total_tokens", 0) or 0
        )

        summary["total_input_cost_usd"] += (
            record.get("input_cost_usd", 0.0) or 0.0
        )

        summary["total_output_cost_usd"] += (
            record.get("output_cost_usd", 0.0) or 0.0
        )

        summary["total_cost_usd"] += (
            record.get("total_cost_usd", 0.0) or 0.0
        )

    return _round_usage_costs(summary)


# ============================================================
# 11. GET DOCUMENT RAG MODEL-WISE USAGE
# ============================================================

def get_document_rag_model_usage():

    records = get_document_rag_usage_records()

    model_summary = {}

    for record in records:

        model_name = record.get(
            "model",
            "unknown"
        )

        if model_name not in model_summary:

            model_summary[model_name] = {
                "model": model_name,
                "total_requests": 0,
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "total_thoughts_tokens": 0,
                "total_tokens": 0,
                "total_cost_usd": 0.0
            }

        item = model_summary[model_name]

        item["total_requests"] += 1

        item["total_input_tokens"] += (
            record.get("input_tokens", 0) or 0
        )

        item["total_output_tokens"] += (
            record.get("output_tokens", 0) or 0
        )

        item["total_thoughts_tokens"] += (
            record.get("thoughts_tokens", 0) or 0
        )

        item["total_tokens"] += (
            record.get("total_tokens", 0) or 0
        )

        item["total_cost_usd"] += (
            record.get("total_cost_usd", 0.0) or 0.0
        )

    results = list(
        model_summary.values()
    )

    for item in results:

        item["total_cost_usd"] = round(
            item["total_cost_usd"],
            8
        )

    return results

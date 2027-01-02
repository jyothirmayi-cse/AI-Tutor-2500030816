from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId

from app.core.database import get_database

questions_collection = get_database()["quiz_questions"]


def _object_id(value: str):
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        return None


def create_question(data: dict) -> str:
    now = datetime.now(timezone.utc)
    data = {**data, "created_at": now, "updated_at": now}
    result = questions_collection.insert_one(data)
    return str(result.inserted_id)


def get_question(question_id: str):
    object_id = _object_id(question_id)
    if object_id is None:
        return None
    question = questions_collection.find_one({"_id": object_id})
    if question:
        question["question_id"] = str(question.pop("_id"))
    return question


def list_questions(course_id: str, topic: str | None = None, difficulty: str | None = None, active_only: bool = True):
    query = {"course_id": course_id}
    if topic:
        query["topic"] = {"$regex": topic.strip(), "$options": "i"}
    if difficulty:
        query["difficulty"] = difficulty
    if active_only:
        query["is_active"] = True
    items = questions_collection.find(query).sort("created_at", -1)
    result = []
    for item in items:
        item["question_id"] = str(item.pop("_id"))
        result.append(item)
    return result


def update_question(question_id: str, changes: dict):
    object_id = _object_id(question_id)
    if object_id is None:
        return None
    changes["updated_at"] = datetime.now(timezone.utc)
    question = questions_collection.find_one_and_update(
        {"_id": object_id}, {"$set": changes}, return_document=True
    )
    if question:
        question["question_id"] = str(question.pop("_id"))
    return question


def delete_question(question_id: str) -> bool:
    object_id = _object_id(question_id)
    if object_id is None:
        return False
    return questions_collection.delete_one({"_id": object_id}).deleted_count > 0

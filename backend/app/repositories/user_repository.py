from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId

from app.core.database import users_collection


def find_user_by_email(email: str):
    return users_collection.find_one({"email": email.strip().lower()})


def find_user_by_username(username: str):
    return users_collection.find_one({"username": username.strip()})


def create_user(user_data: dict):
    result = users_collection.insert_one(user_data)
    return result.inserted_id


def find_user_by_id(user_id: str):
    try:
        object_id = ObjectId(user_id)
    except (InvalidId, TypeError):
        return None
    return users_collection.find_one({"_id": object_id})


def get_all_users():
    return list(users_collection.find().sort("created_at", -1))


def update_user(user_id: str, changes: dict):
    try:
        object_id = ObjectId(user_id)
    except (InvalidId, TypeError):
        return None

    changes["updated_at"] = datetime.now(timezone.utc)
    return users_collection.find_one_and_update(
        {"_id": object_id},
        {"$set": changes},
        return_document=True
    )


def delete_user(user_id: str):
    try:
        object_id = ObjectId(user_id)
    except (InvalidId, TypeError):
        return False
    result = users_collection.delete_one({"_id": object_id})
    return result.deleted_count == 1


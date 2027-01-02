from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId

from app.core.database import get_database

courses_collection = get_database()["courses"]


def create_course(course_data: dict) -> str:
    result = courses_collection.insert_one(course_data)
    return str(result.inserted_id)


def _valid_id(value: str):
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        return None


def get_course(course_id: str):
    object_id = _valid_id(course_id)
    if object_id is None:
        return None
    course = courses_collection.find_one({"_id": object_id})
    if course:
        course["course_id"] = str(course.pop("_id"))
    return course


def list_courses():
    result = []
    for course in courses_collection.find().sort("created_at", -1):
        course["course_id"] = str(course.pop("_id"))
        result.append(course)
    return result


def update_course(course_id: str, changes: dict):
    object_id = _valid_id(course_id)
    if object_id is None:
        return None
    changes["updated_at"] = datetime.now(timezone.utc)
    course = courses_collection.find_one_and_update(
        {"_id": object_id}, {"$set": changes}, return_document=True
    )
    if course:
        course["course_id"] = str(course.pop("_id"))
    return course


def assign_instructors(course_id: str, instructor_ids: list[str]):
    object_id = _valid_id(course_id)
    if object_id is None:
        return None
    course = get_course(course_id)
    if not course:
        return None

    # Migrate the legacy singular field into the canonical list before
    # adding instructors, so an existing instructor is never lost.
    existing_ids = course.get("instructor_ids")
    if existing_ids is None:
        existing_ids = []

    legacy_id = course.get("instructor_id")
    combined_ids = list(dict.fromkeys(
        [str(value) for value in existing_ids]
        + ([str(legacy_id)] if legacy_id else [])
        + [str(value) for value in instructor_ids]
    ))

    result = courses_collection.update_one(
        {"_id": object_id},
        {"$set": {
            "instructor_ids": combined_ids,
            "updated_at": datetime.now(timezone.utc),
        }},
    )
    return get_course(course_id) if result.matched_count else None


def add_learner(course_id: str, learner_id: str):
    object_id = _valid_id(course_id)
    if object_id is None:
        return None
    result = courses_collection.update_one(
        {"_id": object_id, "is_active": True},
        {"$addToSet": {"enrolled_learner_ids": learner_id},
         "$set": {"updated_at": datetime.now(timezone.utc)}},
    )
    return get_course(course_id) if result.matched_count else None


def remove_learner(course_id: str, learner_id: str):
    object_id = _valid_id(course_id)
    if object_id is None:
        return None
    result = courses_collection.update_one(
        {"_id": object_id},
        {"$pull": {"enrolled_learner_ids": learner_id},
         "$set": {"updated_at": datetime.now(timezone.utc)}},
    )
    return get_course(course_id) if result.matched_count else None

from datetime import datetime, timezone
from bson import ObjectId
from bson.errors import InvalidId
from app.core.database import get_database

questions = get_database()["golden_set_questions"]
runs = get_database()["golden_set_runs"]

def _id(value):
    try: return ObjectId(value)
    except (InvalidId, TypeError): return None

def list_questions(topic=None, active_only=True):
    query = {}
    if topic: query["topic"] = {"$regex": topic, "$options": "i"}
    if active_only: query["is_active"] = {"$ne": False}
    result = []
    for item in questions.find(query).sort("id", 1):
        item["question_id"] = str(item.pop("_id"))
        result.append(item)
    return result

def get_question(question_id):
    oid = _id(question_id)
    if oid is None: return None
    item = questions.find_one({"_id": oid})
    if item: item["question_id"] = str(item.pop("_id"))
    return item

def create_question(data):
    now = datetime.now(timezone.utc)
    doc = {**data, "course_id": "dsa", "language": "Java", "is_active": True, "created_at": now, "updated_at": now}
    result = questions.insert_one(doc)
    return get_question(str(result.inserted_id))

def update_question(question_id, changes):
    oid = _id(question_id)
    if oid is None: return None
    changes["updated_at"] = datetime.now(timezone.utc)
    item = questions.find_one_and_update({"_id": oid}, {"$set": changes}, return_document=True)
    if item: item["question_id"] = str(item.pop("_id"))
    return item

def delete_question(question_id):
    oid = _id(question_id)
    return bool(oid and questions.delete_one({"_id": oid}).deleted_count)

def save_run(result):
    doc = {**result, "created_at": datetime.now(timezone.utc)}
    inserted = runs.insert_one(doc)
    doc["run_id"] = str(inserted.inserted_id)
    doc.pop("_id", None)
    return doc

def list_runs(limit=20):
    result = []
    for item in runs.find().sort("created_at", -1).limit(limit):
        item["run_id"] = str(item.pop("_id"))
        result.append(item)
    return result

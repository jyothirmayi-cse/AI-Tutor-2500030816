from datetime import datetime, timezone


def create_course_document(title: str, description: str, created_by: str):
    now = datetime.now(timezone.utc)
    return {
        "title": title,
        "description": description,
        "instructor_ids": [],
        "enrolled_learner_ids": [],
        "created_by": created_by,
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }

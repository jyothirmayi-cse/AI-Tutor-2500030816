from datetime import datetime, timezone


def create_course_document(
    title: str,
    description: str,
    instructor_id: str,
    created_by: str,
):
    now = datetime.now(timezone.utc)
    return {
        "title": title,
        "description": description,
        "instructor_id": instructor_id,
        "created_by": created_by,
        "enrolled_learner_ids": [],
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }

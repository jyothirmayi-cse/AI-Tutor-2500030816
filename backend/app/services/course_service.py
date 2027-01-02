from app.models.course_model import create_course_document
from app.repositories import course_repository, user_repository

def _course_instructor_ids(course: dict) -> set[str]:
    ids = {str(value) for value in (course.get("instructor_ids") or []) if value}
    legacy_id = course.get("instructor_id")
    if legacy_id:
        ids.add(str(legacy_id))
    return ids

def _response(course: dict):
    return {
        "course_id": course["course_id"],
        "title": course.get("title", ""),
        "description": course.get("description", ""),
        "instructor_ids": sorted(_course_instructor_ids(course)),
        "enrolled_learner_ids": course.get("enrolled_learner_ids", []),
        "is_active": course.get("is_active", True),
    }

def _validate_instructor(instructor_id: str):
    instructor = user_repository.find_user_by_id(instructor_id)
    if not instructor or not instructor.get("is_active", False):
        raise ValueError(f"Active instructor not found: {instructor_id}")
    if instructor.get("role") != "instructor":
        raise ValueError(f"User {instructor_id} does not have the instructor role.")

def create_course(data, admin_id: str):
    title = data.title.strip()
    if not title:
        raise ValueError("Course title cannot be empty.")
    course_data = create_course_document(title, data.description.strip(), admin_id)
    course_id = course_repository.create_course(course_data)
    return _response(course_repository.get_course(course_id))

def assign_instructors(course_id: str, instructor_ids: list[str]):
    if not course_repository.get_course(course_id):
        raise ValueError("Course not found.")
    unique_ids = list(dict.fromkeys(str(x).strip() for x in instructor_ids if str(x).strip()))
    if not unique_ids:
        raise ValueError("At least one instructor ID is required.")
    for instructor_id in unique_ids:
        _validate_instructor(instructor_id)
    course = course_repository.assign_instructors(course_id, unique_ids)
    if not course:
        raise ValueError("Course not found.")
    return _response(course)

def list_courses_for_user(user: dict):
    role, user_id = user.get("role"), str(user["_id"])
    courses = course_repository.list_courses()
    if role == "admin":
        selected = courses
    elif role == "instructor":
        selected = [c for c in courses if user_id in _course_instructor_ids(c) and c.get("is_active", True)]
    elif role == "learner":
        selected = [c for c in courses if user_id in {str(x) for x in c.get("enrolled_learner_ids", [])} and c.get("is_active", True)]
    else:
        selected = []
    return [_response(c) for c in selected]

def get_course_for_user(course_id: str, user: dict):
    course = course_repository.get_course(course_id)
    if not course:
        raise ValueError("Course not found.")
    role, user_id = user.get("role"), str(user["_id"])
    if role == "admin":
        return _response(course)
    if role == "instructor":
        if user_id not in _course_instructor_ids(course):
            raise PermissionError("You are not assigned to this course.")
        if not course.get("is_active", True):
            raise ValueError("Course is inactive.")
        return _response(course)
    if role == "learner":
        if not course.get("is_active", True):
            raise ValueError("Course is inactive.")
        if user_id not in {str(x) for x in course.get("enrolled_learner_ids", [])}:
            raise PermissionError("You are not enrolled in this course.")
        return _response(course)
    raise PermissionError("You do not have access to this course.")

def list_course_learners(course_id: str, user: dict):
    course = course_repository.get_course(course_id)
    if not course:
        raise ValueError("Course not found.")
    role, user_id = user.get("role"), str(user["_id"])
    if role != "admin" and not (role == "instructor" and user_id in _course_instructor_ids(course)):
        raise PermissionError("Only an assigned course instructor or an admin can view the learner roster.")
    active, inactive = [], []
    for learner_id in course.get("enrolled_learner_ids", []):
        learner = user_repository.find_user_by_id(learner_id)
        if not learner or learner.get("role") != "learner":
            continue
        item = {"id": str(learner["_id"]), "full_name": learner.get("full_name", ""), "email": learner.get("email", ""), "username": learner.get("username", ""), "is_active": learner.get("is_active", False)}
        (active if item["is_active"] else inactive).append(item)
    return {"course_id": str(course["course_id"]), "learners": active, "inactive_learners": inactive, "total_learners": len(active)+len(inactive), "active_learner_count": len(active), "inactive_learner_count": len(inactive)}

def update_course(course_id: str, data):
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise ValueError("At least one field must be provided.")
    if "title" in changes:
        changes["title"] = changes["title"].strip()
        if not changes["title"]:
            raise ValueError("Course title cannot be empty.")
    if "description" in changes:
        changes["description"] = changes["description"].strip()
    course = course_repository.update_course(course_id, changes)
    if not course:
        raise ValueError("Course not found.")
    return _response(course)

def enroll_learner(course_id: str, learner_id: str, current_user: dict | None = None):
    course = course_repository.get_course(course_id)
    if not course or not course.get("is_active", True):
        raise ValueError("Active course not found.")
    if current_user is not None:
        role, user_id = current_user.get("role"), str(current_user["_id"])
        if role != "admin" and not (role == "instructor" and user_id in _course_instructor_ids(course)):
            raise PermissionError("Only an administrator or an instructor assigned to this course can enrol learners.")
    learner = user_repository.find_user_by_id(learner_id)
    if not learner or not learner.get("is_active", False):
        raise ValueError("Active learner not found.")
    if learner.get("role") != "learner":
        raise ValueError("Only learner accounts can be enrolled.")
    course = course_repository.add_learner(course_id, learner_id)
    if not course:
        raise ValueError("Active course not found.")
    return _response(course)

def unenroll_learner(course_id: str, learner_id: str):
    course = course_repository.remove_learner(course_id, learner_id)
    if not course:
        raise ValueError("Course not found.")
    return _response(course)

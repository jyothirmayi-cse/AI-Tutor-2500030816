from datetime import datetime

from app.models.course_model import create_course_document
from app.repositories import course_repository, user_repository


def _response(course: dict):
    return {
        "course_id": course["course_id"],
        "title": course.get("title", ""),
        "description": course.get("description", ""),
        "instructor_id": course.get("instructor_id", ""),
        "enrolled_learner_ids": course.get("enrolled_learner_ids", []),
        "is_active": course.get("is_active", True),
    }


def _validate_instructor(instructor_id: str):
    instructor = user_repository.find_user_by_id(instructor_id)
    if not instructor or not instructor.get("is_active", False):
        raise ValueError("Active instructor not found.")
    if instructor.get("role") != "instructor":
        raise ValueError("The selected user does not have the instructor role.")


def create_course(data, admin_id: str):
    _validate_instructor(data.instructor_id)
    title = data.title.strip()
    if not title:
        raise ValueError("Course title cannot be empty.")
    course_data = create_course_document(
        title=title,
        description=data.description.strip(),
        instructor_id=data.instructor_id,
        created_by=admin_id,
    )
    course_id = course_repository.create_course(course_data)
    course = course_repository.get_course(course_id)
    return _response(course)


def list_courses_for_user(user: dict):
    role = user.get("role")
    user_id = str(user["_id"])
    courses = course_repository.list_courses()
    if role == "admin":
        selected = courses
    elif role == "instructor":
        selected = [
            course for course in courses
            if course.get("instructor_id") == user_id
            and course.get("is_active", True)
        ]
    elif role == "learner":
        selected = [
            course for course in courses
            if user_id in course.get("enrolled_learner_ids", [])
            and course.get("is_active", True)
        ]
    else:
        selected = []
    return [_response(course) for course in selected]


def get_course_for_user(course_id: str, user: dict):
    course = course_repository.get_course(course_id)
    if not course:
        raise ValueError("Course not found.")

    role = user.get("role")
    user_id = str(user["_id"])
    if role == "admin":
        return _response(course)
    if role == "instructor":
        if course.get("instructor_id") != user_id:
            raise PermissionError("You are not assigned to this course.")
        if not course.get("is_active", True):
            raise ValueError("Course is inactive.")
        return _response(course)
    if role == "learner":
        if not course.get("is_active", True):
            raise ValueError("Course is inactive.")
        if user_id not in course.get("enrolled_learner_ids", []):
            raise PermissionError("You are not enrolled in this course.")
        return _response(course)
    raise PermissionError("You do not have access to this course.")


def list_course_learners(course_id: str, user: dict):
    course = course_repository.get_course(course_id)
    if not course:
        raise ValueError("Course not found.")

    role = user.get("role")
    user_id = str(user["_id"])
    if role != "admin" and not (
        role == "instructor" and course.get("instructor_id") == user_id
    ):
        raise PermissionError("Only the course instructor or an admin can view the learner roster.")

    active_learners = []
    inactive_learners = []
    for learner_id in course.get("enrolled_learner_ids", []):
        learner = user_repository.find_user_by_id(learner_id)
        if not learner or learner.get("role") != "learner":
            continue
        learner_data = {
            "id": str(learner["_id"]),
            "full_name": learner.get("full_name", ""),
            "email": learner.get("email", ""),
            "username": learner.get("username", ""),
            "is_active": learner.get("is_active", False),
        }
        if learner_data["is_active"]:
            active_learners.append(learner_data)
        else:
            inactive_learners.append(learner_data)

    return {
        "course_id": str(course["course_id"]),
        "learners": active_learners,
        "inactive_learners": inactive_learners,
        "total_learners": len(active_learners) + len(inactive_learners),
        "active_learner_count": len(active_learners),
        "inactive_learner_count": len(inactive_learners),
    }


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
    if "instructor_id" in changes:
        _validate_instructor(changes["instructor_id"])
    course = course_repository.update_course(course_id, changes)
    if not course:
        raise ValueError("Course not found.")
    return _response(course)


def enroll_learner(course_id: str, learner_id: str, current_user: dict | None = None):
    course = course_repository.get_course(course_id)
    if not course or not course.get("is_active", True):
        raise ValueError("Active course not found.")
    if current_user is not None:
        role = current_user.get("role")
        user_id = str(current_user["_id"])
        if role != "admin" and not (role == "instructor" and course.get("instructor_id") == user_id):
            raise PermissionError("Only the administrator or instructor assigned to this course can enrol learners.")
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

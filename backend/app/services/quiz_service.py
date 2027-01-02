from app.repositories import quiz_repository
from app.services import course_service


def _public_question(item: dict):
    return {
        "question_id": item["question_id"],
        "course_id": item["course_id"],
        "topic": item.get("topic", ""),
        "question": item.get("question", ""),
        "options": item.get("options", []),
        "difficulty": item.get("difficulty", "medium"),
    }


def _management_question(item: dict):
    return {
        **_public_question(item),
        "correct_option_index": item.get("correct_option_index"),
        "explanation": item.get("explanation", ""),
        "is_active": item.get("is_active", True),
    }


def _authorize_course(course_id: str, user: dict):
    return course_service.get_course_for_user(course_id, user)


def _authorize_editor(course_id: str, user: dict):
    course = course_service.get_course_for_user(course_id, user)
    if user.get("role") not in {"admin", "instructor"}:
        raise PermissionError("Only an administrator or assigned instructor can manage quiz questions.")
    return course


def create_question(data, user: dict):
    _authorize_editor(data.course_id, user)
    payload = data.model_dump()
    payload.update({"is_active": True, "created_by": str(user["_id"])})
    question_id = quiz_repository.create_question(payload)
    item = quiz_repository.get_question(question_id)
    return _management_question(item)


def list_questions(course_id: str, user: dict, topic=None, difficulty=None, count=30, include_answers=False):
    _authorize_course(course_id, user)
    editor = user.get("role") in {"admin", "instructor"}
    items = quiz_repository.list_questions(
        course_id, topic=topic, difficulty=difficulty, active_only=not (editor and include_answers)
    )[:count]
    return [_management_question(item) if editor and include_answers else _public_question(item) for item in items]


def update_question(question_id: str, data, user: dict):
    item = quiz_repository.get_question(question_id)
    if not item:
        raise ValueError("Quiz question not found.")
    _authorize_editor(item["course_id"], user)
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise ValueError("At least one field must be provided.")
    if "topic" in changes:
        changes["topic"] = changes["topic"].strip()
    if "question" in changes:
        changes["question"] = changes["question"].strip()
    if "explanation" in changes:
        changes["explanation"] = changes["explanation"].strip()
    if "options" in changes:
        changes["options"] = [value.strip() for value in changes["options"]]
        if any(not value for value in changes["options"]) or len({v.casefold() for v in changes["options"]}) != len(changes["options"]):
            raise ValueError("Options must be non-empty and unique.")
    final_options = changes.get("options", item.get("options", []))
    final_correct = changes.get("correct_option_index", item.get("correct_option_index", 0))
    if final_correct >= len(final_options):
        raise ValueError("correct_option_index must refer to an existing option.")
    updated = quiz_repository.update_question(question_id, changes)
    return _management_question(updated)


def delete_question(question_id: str, user: dict):
    item = quiz_repository.get_question(question_id)
    if not item:
        raise ValueError("Quiz question not found.")
    _authorize_editor(item["course_id"], user)
    if not quiz_repository.delete_question(question_id):
        raise ValueError("Quiz question not found.")
    return {"success": True, "question_id": question_id}


def submit_answers(course_id: str, answers: dict, user: dict):
    _authorize_course(course_id, user)
    results = []
    score = 0
    for question_id, selected_index in answers.items():
        item = quiz_repository.get_question(question_id)
        if not item or item.get("course_id") != course_id or not item.get("is_active", True):
            raise ValueError(f"Question {question_id} is unavailable for this course.")
        if not isinstance(selected_index, int) or isinstance(selected_index, bool) or selected_index < 0 or selected_index >= len(item.get("options", [])):
            raise ValueError(f"Invalid selected option for question {question_id}.")
        correct = selected_index == item.get("correct_option_index")
        score += int(correct)
        results.append({
            "question_id": question_id,
            "selected_option_index": selected_index,
            "is_correct": correct,
            "correct_option_index": item.get("correct_option_index"),
            "explanation": item.get("explanation", ""),
        })
    return {
        "success": True,
        "total_questions": len(results),
        "correct_answers": score,
        "score_percentage": round(score * 100 / len(results), 2) if results else 0,
        "results": results,
    }


def retrieve_quiz_questions(course_id: str, user: dict, topic=None, difficulty=None, count=5):
    """Safe tool response: never includes answer keys or explanations."""
    questions = list_questions(course_id, user, topic, difficulty, count, include_answers=False)
    return {"course_id": course_id, "result_count": len(questions), "questions": questions}

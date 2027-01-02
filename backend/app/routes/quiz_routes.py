from fastapi import APIRouter, Depends, HTTPException, status, Query

from app.core.security import get_current_user
from app.schemas.quiz_schema import (
    QuizQuestionCreate, QuizQuestionUpdate, QuizRetrievalRequest, QuizSubmissionRequest
)
from app.services import quiz_service

router = APIRouter(prefix="/quizzes")


def _handle_error(error: Exception):
    if isinstance(error, PermissionError):
        raise HTTPException(status_code=403, detail=str(error)) from error
    if isinstance(error, ValueError):
        raise HTTPException(status_code=404 if "not found" in str(error).lower() else 400, detail=str(error)) from error
    raise error


@router.post("/questions", status_code=status.HTTP_201_CREATED, summary="Create quiz question (admin or assigned instructor)",
    tags=["Instructor - Quiz Management"])
def create_question(request: QuizQuestionCreate, user=Depends(get_current_user)):
    try:
        return {"success": True, "question": quiz_service.create_question(request, user)}
    except (ValueError, PermissionError) as error:
        _handle_error(error)


@router.get("/questions", summary="List quiz questions accessible to current user",
    tags=["Shared - Quiz Access"])
def list_questions(
    course_id: str,
    topic: str | None = None,
    difficulty: str | None = None,
    count: int = 30,
    include_answers: bool = Query(False, description="true includes answer keys for Admins and assigned Instructors; false returns learner-safe questions. Learners always receive answer-free questions."),
    user=Depends(get_current_user),
):
    if count < 1 or count > 100:
        raise HTTPException(status_code=400, detail="count must be between 1 and 100.")
    if difficulty and difficulty not in {"easy", "medium", "hard"}:
        raise HTTPException(status_code=400, detail="difficulty must be easy, medium or hard.")
    try:
        questions = quiz_service.list_questions(course_id, user, topic, difficulty, count, include_answers)
        return {"success": True, "questions": questions, "count": len(questions)}
    except (ValueError, PermissionError) as error:
        _handle_error(error)


@router.put("/questions/{question_id}", summary="Update quiz question (admin or assigned instructor)",
    tags=["Instructor - Quiz Management"])
def update_question(question_id: str, request: QuizQuestionUpdate, user=Depends(get_current_user)):
    try:
        return {"success": True, "question": quiz_service.update_question(question_id, request, user)}
    except (ValueError, PermissionError) as error:
        _handle_error(error)


@router.delete("/questions/{question_id}", summary="Delete quiz question (admin or assigned instructor)",
    tags=["Instructor - Quiz Management"])
def delete_question(question_id: str, user=Depends(get_current_user)):
    try:
        return quiz_service.delete_question(question_id, user)
    except (ValueError, PermissionError) as error:
        _handle_error(error)


@router.post("/retrieve", summary="Retrieve quiz questions without exposing answers",
    tags=["Learner - Quizzes"])
def retrieve_questions(request: QuizRetrievalRequest, user=Depends(get_current_user)):
    try:
        result = quiz_service.retrieve_quiz_questions(
            request.course_id, user, request.topic, request.difficulty, request.count
        )
        return {"success": True, **result}
    except (ValueError, PermissionError) as error:
        _handle_error(error)


@router.post("/submit", summary="Submit quiz answers and receive grading feedback",
    tags=["Learner - Quizzes"])
def submit_quiz(request: QuizSubmissionRequest, user=Depends(get_current_user)):
    try:
        return quiz_service.submit_answers(request.course_id, request.answers, user)
    except (ValueError, PermissionError) as error:
        _handle_error(error)

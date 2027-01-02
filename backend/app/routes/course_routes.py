from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import get_current_admin, get_current_user
from app.schemas.course_schema import CourseCreateRequest, CourseUpdateRequest
from app.services import course_service

router = APIRouter(prefix="/courses", tags=["Courses"])


@router.post("/", status_code=status.HTTP_201_CREATED, summary="Create course (admin)")
def create_course(
    request: CourseCreateRequest,
    admin=Depends(get_current_admin),
):
    try:
        return course_service.create_course(request, str(admin["_id"]))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.get("/", summary="List courses available to current user")
def list_courses(current_user=Depends(get_current_user)):
    return {
        "success": True,
        "courses": course_service.list_courses_for_user(current_user),
    }


@router.put("/{course_id}", summary="Update course (admin)")
def update_course(
    course_id: str,
    request: CourseUpdateRequest,
    _admin=Depends(get_current_admin),
):
    try:
        return course_service.update_course(course_id, request)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/{course_id}/learners/{learner_id}", summary="Enroll learner (admin)")
def enroll_learner(
    course_id: str,
    learner_id: str,
    _admin=Depends(get_current_admin),
):
    try:
        return course_service.enroll_learner(course_id, learner_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.delete("/{course_id}/learners/{learner_id}", summary="Remove learner from course (admin)")
def unenroll_learner(
    course_id: str,
    learner_id: str,
    _admin=Depends(get_current_admin),
):
    try:
        return course_service.unenroll_learner(course_id, learner_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

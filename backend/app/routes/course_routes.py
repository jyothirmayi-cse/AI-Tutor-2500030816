from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import get_current_admin, get_current_user
from app.schemas.course_schema import (
    CourseCreateRequest, CourseInstructorAssignRequest, CourseUpdateRequest
)
from app.services import course_service

router = APIRouter(prefix="/courses")


@router.post("/", status_code=status.HTTP_201_CREATED, summary="Create course (admin)",
             tags=["Admin - Course Management"])
def create_course(request: CourseCreateRequest, admin=Depends(get_current_admin)):
    try:
        return course_service.create_course(request, str(admin["_id"]))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/{course_id}/instructors", summary="Assign instructors to course (admin)",
             tags=["Admin - Course Management"])
def assign_instructors(course_id: str, request: CourseInstructorAssignRequest,
                       _admin=Depends(get_current_admin)):
    try:
        return course_service.assign_instructors(course_id, request.instructor_ids)
    except ValueError as error:
        raise HTTPException(status_code=404 if str(error) == "Course not found." else 400,
                            detail=str(error)) from error


@router.get("/", summary="List courses available to current user", tags=["Learner - Courses"])
def list_courses(current_user=Depends(get_current_user)):
    return {"success": True, "courses": course_service.list_courses_for_user(current_user)}


@router.get("/{course_id}", summary="Get course details within role access", tags=["Shared - Courses"])
def get_course(course_id: str, current_user=Depends(get_current_user)):
    try:
        return course_service.get_course_for_user(course_id, current_user)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/{course_id}/learners", summary="List course learners (admin or assigned instructor)",
            tags=["Instructor - Course Management"])
def list_course_learners(course_id: str, current_user=Depends(get_current_user)):
    try:
        return course_service.list_course_learners(course_id, current_user)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.put("/{course_id}", summary="Update course (admin)", tags=["Admin - Course Management"])
def update_course(course_id: str, request: CourseUpdateRequest, _admin=Depends(get_current_admin)):
    try:
        return course_service.update_course(course_id, request)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/{course_id}/learners/{learner_id}", summary="Enroll learner (admin or assigned instructor)",
             description="Admins can enrol in any course; instructors can enrol only in courses assigned to them.",
             tags=["Instructor - Course Management"])
def enroll_learner(course_id: str, learner_id: str, current_user=Depends(get_current_user)):
    try:
        return course_service.enroll_learner(course_id, learner_id, current_user)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.delete("/{course_id}/learners/{learner_id}", summary="Remove learner from course (admin)",
               tags=["Admin - Course Management"])
def unenroll_learner(course_id: str, learner_id: str, _admin=Depends(get_current_admin)):
    try:
        return course_service.unenroll_learner(course_id, learner_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

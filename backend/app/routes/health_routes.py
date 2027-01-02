from fastapi import APIRouter

router = APIRouter()


@router.get("/health",summary="Check application health",description="Confirms that the backend process is responding. It does not verify database or model connectivity.",
    tags=["System - Health"])
def health_check():
    return {"success": True,"message": "AI Tutor backend is running","status": "healthy"}
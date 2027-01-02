from fastapi import APIRouter

router = APIRouter()


@router.get("/health",tags=["Health"],summary="Check application health",description="Confirms that the backend process is responding. It does not verify database or model connectivity.")
def health_check():
    return {"success": True,"message": "AI Tutor backend is running","status": "healthy"}
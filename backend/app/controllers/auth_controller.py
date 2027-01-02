from fastapi import HTTPException, status

from app.schemas.user_schema import UserLoginRequest
from app.services.auth_service import login_user


def login_user_controller(login_data: UserLoginRequest):
    try:
        result = login_user(
            username=login_data.username,
            password=login_data.password
        )
        return {
            "success": True,
            "message": "Login successful",
            "access_token": result["access_token"],
            "token_type": "bearer",
            "user": result["user"]
        }
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(error)
        ) from error
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process login"
        ) from error

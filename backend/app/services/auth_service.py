from app.core.security import create_access_token, verify_password
from app.repositories import user_repository


def login_user(username: str, password: str):
    user = user_repository.find_user_by_username(username.strip())

    if not user or not verify_password(password, user.get("password_hash", "")):
        raise ValueError("Invalid username or password")

    if not user.get("is_active", False):
        raise ValueError("User account is inactive")

    public_user = {
        "id": str(user["_id"]),
        "full_name": user.get("full_name", ""),
        "gender": user.get("gender", ""),
        "location": user.get("location", ""),
        "email": user.get("email", ""),
        "username": user.get("username", ""),
        "contact_number": user.get("contact_number", ""),
        "role": user.get("role", "learner"),
        "is_active": user.get("is_active", False),
    }

    return {
        "access_token": create_access_token(
            user_id=public_user["id"],
            role=public_user["role"],
        ),
        "user": public_user,
    }

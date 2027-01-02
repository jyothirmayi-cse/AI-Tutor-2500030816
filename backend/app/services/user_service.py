from app.core.security import hash_password
from app.models.user_model import create_user_document
from app.repositories import user_repository


def _public_user(user):
    return {
        "id": str(user.get("_id", user.get("id", ""))),
        "full_name": user.get("full_name", ""),
        "gender": user.get("gender", ""),
        "location": user.get("location", ""),
        "email": user.get("email", ""),
        "username": user.get("username", ""),
        "contact_number": user.get("contact_number", ""),
        "role": user.get("role", "learner"),
        "is_active": user.get("is_active", False)
    }


def register_user(user_data):
    full_name = user_data.full_name.strip()
    email = str(user_data.email).strip().lower()
    username = user_data.username.strip()

    if not full_name:
        raise ValueError("Full name cannot be empty.")
    if not username:
        raise ValueError("Username cannot be empty.")

    if user_repository.find_user_by_email(email):
        raise ValueError("Email already registered")
    if user_repository.find_user_by_username(username):
        raise ValueError("Username already taken")

    user_document = create_user_document(
        full_name=full_name,
        gender=user_data.gender,
        location=user_data.location,
        email=email,
        username=username,
        password_hash=hash_password(user_data.password),
        contact_number=user_data.contact_number,
        role=user_data.role
    )
    user_id = user_repository.create_user(user_document)
    user_document["_id"] = user_id
    return _public_user(user_document)


def list_users():
    return [_public_user(user) for user in user_repository.get_all_users()]


def get_user(user_id: str):
    user = user_repository.find_user_by_id(user_id)
    if not user:
        raise ValueError("User not found")
    return _public_user(user)


def update_user(user_id: str, update_data):
    changes = update_data.model_dump(
        exclude_unset=True,
        exclude_none=True,
    )
    if not changes:
        raise ValueError("At least one field must be provided")

    if "full_name" in changes:
        changes["full_name"] = changes["full_name"].strip()
        if not changes["full_name"]:
            raise ValueError("Full name cannot be empty")

    if "email" in changes:
        changes["email"] = str(changes["email"]).strip().lower()
        existing = user_repository.find_user_by_email(changes["email"])
        if existing and str(existing["_id"]) != user_id:
            raise ValueError("Email already registered")

    if "username" in changes:
        changes["username"] = changes["username"].strip()
        if not changes["username"]:
            raise ValueError("Username cannot be empty")
        existing = user_repository.find_user_by_username(changes["username"])
        if existing and str(existing["_id"]) != user_id:
            raise ValueError("Username already taken")

    user = user_repository.update_user(user_id, changes)
    if not user:
        raise ValueError("User not found")
    return _public_user(user)


def set_user_status(user_id: str, is_active: bool):
    user = user_repository.update_user(user_id, {"is_active": is_active})
    if not user:
        raise ValueError("User not found")
    return _public_user(user)


def remove_user(user_id: str):
    if not user_repository.delete_user(user_id):
        raise ValueError("User not found")
    return {"success": True, "message": "User deleted successfully."}


def create_instructor(user_data):
    """Create an active instructor account; called only by an authenticated admin route."""
    full_name = user_data.full_name.strip()
    email = str(user_data.email).strip().lower()
    username = user_data.username.strip()
    if not full_name or not username:
        raise ValueError("Full name and username cannot be empty.")
    if user_repository.find_user_by_email(email):
        raise ValueError("Email already registered.")
    if user_repository.find_user_by_username(username):
        raise ValueError("Username already taken.")
    user_document = create_user_document(
        full_name=full_name,
        gender=user_data.gender,
        location=user_data.location.strip(),
        email=email,
        username=username,
        password_hash=hash_password(user_data.password),
        contact_number=user_data.contact_number.strip(),
        role="instructor",
    )
    user_id = user_repository.create_user(user_document)
    user_document["_id"] = user_id
    return _public_user(user_document)


def create_learner(user_data):
    """Create an active learner account; called only by an authenticated admin route."""
    full_name = user_data.full_name.strip()
    email = str(user_data.email).strip().lower()
    username = user_data.username.strip()
    if not full_name or not username:
        raise ValueError("Full name and username cannot be empty.")
    if user_repository.find_user_by_email(email):
        raise ValueError("Email already registered.")
    if user_repository.find_user_by_username(username):
        raise ValueError("Username already taken.")
    user_document = create_user_document(
        full_name=full_name,
        gender=user_data.gender,
        location=user_data.location.strip(),
        email=email,
        username=username,
        password_hash=hash_password(user_data.password),
        contact_number=user_data.contact_number.strip(),
        role="learner",
    )
    user_id = user_repository.create_user(user_document)
    user_document["_id"] = user_id
    return _public_user(user_document)

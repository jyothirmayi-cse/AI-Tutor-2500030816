import base64
import hashlib
import hmac
import json
import time

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash

from app.core.config import settings
from app.repositories import user_repository

password_hash = PasswordHash.recommended()
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hash.verify(plain_password, hashed_password)


def create_access_token(user_id: str, role: str) -> str:
    """Create a custom signed access token (not a JWT)."""
    payload = {
        "user_id": user_id,
        "role": role,
        "expires_at": int(time.time())
        + settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }
    payload_bytes = json.dumps(
        payload,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    encoded_payload = base64.urlsafe_b64encode(
        payload_bytes
    ).rstrip(b"=").decode("ascii")

    signature = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        encoded_payload.encode("ascii"),
        hashlib.sha256,
    ).digest()
    encoded_signature = base64.urlsafe_b64encode(
        signature
    ).rstrip(b"=").decode("ascii")

    return f"{encoded_payload}.{encoded_signature}"


def _decode_access_token(token: str) -> dict:
    """Verify a custom signed access token and its expiry."""
    try:
        encoded_payload, encoded_signature = token.split(".")
        expected_signature = hmac.new(
            settings.SECRET_KEY.encode("utf-8"),
            encoded_payload.encode("ascii"),
            hashlib.sha256,
        ).digest()
        actual_signature = base64.urlsafe_b64decode(
            encoded_signature
            + "=" * (-len(encoded_signature) % 4)
        )

        if not hmac.compare_digest(expected_signature, actual_signature):
            raise ValueError("Invalid token signature")

        payload_bytes = base64.urlsafe_b64decode(
            encoded_payload + "=" * (-len(encoded_payload) % 4)
        )
        payload = json.loads(payload_bytes.decode("utf-8"))

        if not isinstance(payload, dict):
            raise ValueError("Invalid token payload")

        expires_at = payload.get("expires_at")
        if not isinstance(expires_at, int) or expires_at <= int(time.time()):
            raise ValueError("Token has expired")

        if not payload.get("user_id"):
            raise ValueError("Token user is missing")

        return payload
    except (ValueError, TypeError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid or expired access token") from error


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme)
):
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication is required.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    try:
        payload = _decode_access_token(credentials.credentials)
        user = user_repository.find_user_by_id(payload.get("user_id", ""))
        if not user or not user.get("is_active", False):
            raise ValueError("User account is unavailable.")
        return user
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(error),
            headers={"WWW-Authenticate": "Bearer"}
        ) from error


def get_current_admin(current_user=Depends(get_current_user)):
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access is required."
        )
    return current_user

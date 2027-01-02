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
    """Create a signed token that expires after the configured duration."""
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user_id,
        "role": role,
        "exp": int(time.time()) + settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    }

    def encode_part(value):
        raw = json.dumps(value, separators=(",", ":")).encode()
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

    message = f"{encode_part(header)}.{encode_part(payload)}"
    signature = hmac.new(
        settings.SECRET_KEY.encode(),
        message.encode(),
        hashlib.sha256
    ).digest()
    encoded_signature = base64.urlsafe_b64encode(signature).rstrip(b"=").decode()
    return f"{message}.{encoded_signature}"


def _decode_access_token(token: str) -> dict:
    """Verify the token signature and expiry before reading its user ID."""
    try:
        header_part, payload_part, signature_part = token.split(".")
        message = f"{header_part}.{payload_part}"
        expected = hmac.new(
            settings.SECRET_KEY.encode(),
            message.encode(),
            hashlib.sha256
        ).digest()
        actual = base64.urlsafe_b64decode(
            signature_part + "=" * (-len(signature_part) % 4)
        )

        if not hmac.compare_digest(expected, actual):
            raise ValueError("Invalid token signature")

        payload_text = base64.urlsafe_b64decode(
            payload_part + "=" * (-len(payload_part) % 4)
        )
        payload = json.loads(payload_text)

        if payload.get("exp", 0) < time.time():
            raise ValueError("Token has expired")

        return payload
    except Exception as error:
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
        user = user_repository.find_user_by_id(payload.get("sub", ""))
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

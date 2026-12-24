import base64
import hashlib
import hmac
import json
import os
from datetime import datetime, timedelta

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings

bearer_scheme = HTTPBearer(auto_error=False)


def auth_required() -> bool:
    return bool(get_settings().app_password)


def create_token(subject: str = "doctor", user_id: int | None = None, is_admin: bool = False) -> tuple[str, int]:
    settings = get_settings()
    expires = datetime.utcnow() + timedelta(hours=settings.auth_token_hours)
    payload = {"sub": subject, "user_id": user_id, "is_admin": is_admin, "exp": int(expires.timestamp())}
    payload_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    payload_part = base64.urlsafe_b64encode(payload_bytes).decode("ascii").rstrip("=")
    signature = _sign(payload_part, settings.auth_secret)
    token = f"{payload_part}.{signature}"
    return token, settings.auth_token_hours * 3600


def verify_password(password: str) -> bool:
    expected = get_settings().app_password or ""
    return bool(expected) and hmac.compare_digest(password, expected)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"pbkdf2_sha256${base64.urlsafe_b64encode(salt).decode('ascii').rstrip('=')}${base64.urlsafe_b64encode(digest).decode('ascii').rstrip('=')}"


def verify_password_hash(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        algorithm, salt_part, digest_part = password_hash.split("$", 2)
        if algorithm != "pbkdf2_sha256":
            return False
        salt = base64.urlsafe_b64decode(_pad_base64(salt_part))
        expected = base64.urlsafe_b64decode(_pad_base64(digest_part))
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def require_auth(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> None:
    if not auth_required():
        return
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Authentication required")
    if not verify_token(credentials.credentials):
        raise HTTPException(status_code=401, detail="Invalid or expired token")


def verify_token(token: str) -> bool:
    payload = token_payload(token)
    return bool(payload and int(payload.get("exp", 0)) > int(datetime.utcnow().timestamp()))


def token_payload(token: str) -> dict | None:
    settings = get_settings()
    try:
        payload_part, signature = token.split(".", 1)
        expected_signature = _sign(payload_part, settings.auth_secret)
        if not hmac.compare_digest(signature, expected_signature):
            return None
        payload_json = base64.urlsafe_b64decode(_pad_base64(payload_part)).decode("utf-8")
        return json.loads(payload_json)
    except Exception:
        return None


def _sign(payload_part: str, secret: str) -> str:
    digest = hmac.new(secret.encode("utf-8"), payload_part.encode("ascii"), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def _pad_base64(value: str) -> bytes:
    return (value + "=" * (-len(value) % 4)).encode("ascii")

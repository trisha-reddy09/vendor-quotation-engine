"""Authentication and role-based access control (Sprint 11).

Passwords: PBKDF2-HMAC-SHA256 from the Python standard library (600,000
iterations, random 16-byte salt) - no extra dependency and the OWASP-recommended
setting for PBKDF2. Tokens: signed JWTs (HS256) carrying the user id and role.

Roles and what they may change (everyone signed in may read):
    admin        everything, including user management
    procurement  vendors, quotes, deliveries, RFQs, AI extraction, ranking profiles
    executive    award RFQs (approval is kept separate from preparing the RFQ)
    sales        read-only: sees vendors, rankings and RFQs to price client proposals
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Callable

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db

ROLES = ("admin", "procurement", "sales", "executive")
WRITE_ROLES = ("admin", "procurement")
APPROVER_ROLES = ("admin", "executive")

PBKDF2_ITERATIONS = 600_000
JWT_ALGORITHM = "HS256"
TOKEN_MINUTES = int(os.getenv("ACCESS_TOKEN_MINUTES", "480"))  # one working day

# Set JWT_SECRET in .env for any shared deployment. The fallback is generated at
# start-up, so tokens simply stop working after a restart instead of being forgeable.
JWT_SECRET = os.getenv("JWT_SECRET") or secrets.token_urlsafe(48)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


# ---------- passwords ----------

def hash_password(password: str, iterations: int = PBKDF2_ITERATIONS) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    b64 = lambda b: base64.b64encode(b).decode()  # noqa: E731
    return f"pbkdf2_sha256${iterations}${b64(salt)}${b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt, digest = stored.split("$")
    except ValueError:
        return False
    if algo != "pbkdf2_sha256":
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.b64decode(salt), int(iterations))
    return hmac.compare_digest(candidate, base64.b64decode(digest))  # constant-time comparison


# ---------- tokens ----------

def create_access_token(user: dict) -> tuple[str, datetime]:
    expires = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTES)
    payload = {"sub": str(user["id"]), "role": user["role"], "name": user["full_name"], "exp": expires}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM), expires


def _unauthorized(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"error": "unauthorized", "message": message},
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(token: str | None = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> dict:
    """Decode the bearer token and load the (still active) user it belongs to."""
    if not token:
        raise _unauthorized("Not signed in")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise _unauthorized("Session expired - please sign in again")
    except jwt.InvalidTokenError:
        raise _unauthorized("Invalid token")
    user = db.execute(
        text("SELECT id, email, full_name, role, is_active FROM users WHERE id = :id"),
        {"id": int(payload["sub"])},
    ).mappings().first()
    if user is None or not user["is_active"]:
        raise _unauthorized("Account is disabled")
    return dict(user)


def _forbidden(user: dict, roles: tuple[str, ...]) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={"error": "forbidden",
                "message": f"Role '{user['role']}' cannot do this; requires one of: {', '.join(roles)}"},
    )


def require_roles(*roles: str) -> Callable:
    """Endpoint dependency: only these roles may call it."""
    def checker(user: dict = Depends(get_current_user)) -> dict:
        if user["role"] not in roles:
            raise _forbidden(user, roles)
        return user
    return checker


def authorize(write_roles: tuple[str, ...] = WRITE_ROLES) -> Callable:
    """Router dependency: any signed-in user may read (GET); changes need a write role."""
    def checker(request: Request, user: dict = Depends(get_current_user)) -> dict:
        if request.method not in ("GET", "HEAD", "OPTIONS") and user["role"] not in write_roles:
            raise _forbidden(user, write_roles)
        return user
    return checker

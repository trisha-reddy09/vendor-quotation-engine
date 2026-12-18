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

from typing import Iterator

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import engine, get_db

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
        text("""SELECT u.id, u.email, u.full_name, u.role, u.is_active,
                       u.tenant_id, t.name AS tenant_name, t.status AS tenant_status, t.trial_ends_at,
                       t.plan_code, p.name AS plan_name, p.features, p.max_users
                FROM users u
                JOIN tenants t ON t.id = u.tenant_id
                JOIN plans p ON p.code = t.plan_code
                WHERE u.id = :id"""),
        {"id": int(payload["sub"])},
    ).mappings().first()
    if user is None or not user["is_active"]:
        raise _unauthorized("Account is disabled")
    if user["tenant_status"] == "suspended":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail={"error": "suspended", "message": "This subscription is suspended"})
    user = dict(user)
    user["trial_expired"] = bool(
        user["tenant_status"] == "trial" and user["trial_ends_at"]
        and user["trial_ends_at"] < datetime.now()
    )
    return user


# ---------- tenant isolation (Sprint 12) ----------

def get_tenant_db(user: dict = Depends(get_current_user)) -> Iterator:
    """Database session that can only see the signed-in user's tenant.

    SET ROLE switches to vqe_app, a role without superuser rights, so PostgreSQL
    row-level security applies; app.tenant_id tells the policies which tenant
    that is.

    The session is pinned to ONE connection. A normal Session hands its
    connection back to the pool on every commit(), so the next query could run
    on a different connection without the role (seeing every tenant), and the
    role-switched connection could be given to another request. Both settings
    are reset before the connection goes back to the pool.
    """
    conn = engine.connect()
    try:
        conn.execute(text("SET ROLE vqe_app"))
        conn.execute(text("SELECT set_config('app.tenant_id', :t, false)"), {"t": str(user["tenant_id"])})
        conn.commit()
        db = Session(bind=conn, autoflush=False)
        try:
            yield db
        finally:
            db.close()
    finally:
        try:
            conn.rollback()
            conn.execute(text("RESET ROLE"))
            conn.execute(text("SELECT set_config('app.tenant_id', '', false)"))
            conn.commit()
            conn.close()
        except Exception:
            conn.invalidate()  # never hand a tenant-bound connection to another request


def require_feature(feature: str) -> Callable:
    """Endpoint/router dependency: the tenant's subscription plan must include this feature."""
    def checker(user: dict = Depends(get_current_user)) -> dict:
        if not (user.get("features") or {}).get(feature):
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail={"error": "plan_upgrade_required", "feature": feature,
                        "message": f"Your {user['plan_name']} plan does not include '{feature.replace('_', ' ')}'. "
                                   f"Upgrade under Subscription."},
            )
        return user
    return checker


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
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return user
        if user["role"] not in write_roles:
            raise _forbidden(user, write_roles)
        if user["trial_expired"]:
            raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED,
                                detail={"error": "trial_expired",
                                        "message": "The free trial has ended - choose a plan to keep making changes"})
        return user
    return checker

"""Sign-in and user management (Sprint 11)."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import bad_request, conflict, not_found
from app.security import (
    ROLES, _unauthorized, create_access_token, get_current_user, hash_password, require_roles, verify_password,
)

router = APIRouter(tags=["Authentication"])

USER_COLUMNS = "id, email, full_name, role, is_active, created_at, last_login_at"


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=10, max_length=128, description="At least 10 characters")
    role: str = Field(..., description=f"One of {', '.join(ROLES)}")


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=120)
    role: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(None, min_length=10, max_length=128)


@router.post("/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Exchange email + password for a bearer token (OAuth2 password flow, so Swagger's
    Authorize button works). The same message is used for every failure so the
    response does not reveal which emails exist."""
    user = db.execute(
        text("SELECT id, email, full_name, role, is_active, password_hash FROM users WHERE LOWER(email) = LOWER(:e)"),
        {"e": form.username.strip()},
    ).mappings().first()
    if user is None or not user["is_active"] or not verify_password(form.password, user["password_hash"]):
        raise _unauthorized("Incorrect email or password")
    db.execute(text("UPDATE users SET last_login_at = CURRENT_TIMESTAMP WHERE id = :id"), {"id": user["id"]})
    db.commit()
    token, expires = create_access_token(dict(user))
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_at": expires.isoformat(),
        "user": {k: user[k] for k in ("id", "email", "full_name", "role")},
    }


@router.get("/auth/me")
def me(user: dict = Depends(get_current_user)):
    """The signed-in user."""
    return user


@router.get("/users")
def list_users(admin: dict = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    """Users of the admin's own company only (users has no row-level security, so filter here)."""
    return db.execute(text(f"SELECT {USER_COLUMNS} FROM users WHERE tenant_id = :t ORDER BY id"),
                      {"t": admin["tenant_id"]}).mappings().all()


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(body: UserCreate, admin: dict = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    if body.role not in ROLES:
        raise bad_request(f"role must be one of {', '.join(ROLES)}", field="role")
    if db.execute(text("SELECT 1 FROM users WHERE LOWER(email) = LOWER(:e)"), {"e": body.email}).first():
        raise conflict(f"A user with email {body.email} already exists")
    active = db.execute(text("SELECT COUNT(*) FROM users WHERE tenant_id = :t AND is_active"),
                        {"t": admin["tenant_id"]}).scalar_one()
    if admin["max_users"] is not None and active >= admin["max_users"]:
        raise HTTPException(status_code=402, detail={
            "error": "plan_upgrade_required",
            "message": f"The {admin['plan_name']} plan allows {admin['max_users']} users - upgrade to add more"})
    row = db.execute(
        text(f"""INSERT INTO users (tenant_id, email, full_name, password_hash, role)
                 VALUES (:tenant_id, :email, :full_name, :hash, :role) RETURNING {USER_COLUMNS}"""),
        {"tenant_id": admin["tenant_id"], "email": body.email.lower(), "full_name": body.full_name,
         "hash": hash_password(body.password), "role": body.role},
    ).mappings().first()
    db.commit()
    return row


@router.patch("/users/{user_id}")
def update_user(user_id: int, body: UserUpdate, admin: dict = Depends(require_roles("admin")),
                db: Session = Depends(get_db)):
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise bad_request("No fields were provided to update")
    if "role" in changes and changes["role"] not in ROLES:
        raise bad_request(f"role must be one of {', '.join(ROLES)}", field="role")
    if user_id == admin["id"] and (changes.get("is_active") is False or changes.get("role", "admin") != "admin"):
        raise bad_request("You cannot disable or demote your own account")
    if "password" in changes:
        changes["password_hash"] = hash_password(changes.pop("password"))
    sets = ", ".join(f"{k} = :{k}" for k in changes)
    row = db.execute(text(f"UPDATE users SET {sets} WHERE id = :id AND tenant_id = :t RETURNING {USER_COLUMNS}"),
                     {**changes, "id": user_id, "t": admin["tenant_id"]}).mappings().first()
    if row is None:
        raise not_found("User", user_id)
    db.commit()
    return row

"""Subscriber companies (tenants) and subscription plans (Sprint 12).

Payment collection is out of scope for the intern module: changing plan here
simulates what the main ERP's payment gateway would confirm.
"""

import math
import re
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import bad_request, conflict, not_found
from app.security import create_access_token, get_current_user, get_tenant_db, hash_password, require_roles

router = APIRouter(tags=["Tenants & Subscription"])

TRIAL_DAYS = 14


class SignupIn(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=150)
    admin_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=10, max_length=128)


class PlanChange(BaseModel):
    plan_code: str


def _plans(db: Session):
    rows = db.execute(text("SELECT code, name, monthly_price_inr, max_users, features FROM plans "
                           "ORDER BY monthly_price_inr")).mappings().all()
    return [{**r, "monthly_price_inr": float(r["monthly_price_inr"])} for r in rows]


@router.get("/plans")
def list_plans(db: Session = Depends(get_db)):
    """Public price list: Basic, Professional and Enterprise with their features."""
    return _plans(db)


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(body: SignupIn, db: Session = Depends(get_db)):
    """Start a 14-day Professional trial: creates the company, its admin user and a
    default ranking profile, then signs the admin in."""
    if db.execute(text("SELECT 1 FROM users WHERE LOWER(email) = LOWER(:e)"), {"e": body.email}).first():
        raise conflict("An account with this email already exists - sign in instead")
    base = re.sub(r"[^a-z0-9]+", "-", body.company_name.lower()).strip("-")[:50] or "company"
    slug, n = base, 1
    while db.execute(text("SELECT 1 FROM tenants WHERE slug = :s"), {"s": slug}).first():
        n += 1
        slug = f"{base}-{n}"
    tenant_id = db.execute(
        text("""INSERT INTO tenants (name, slug, plan_code, status, trial_ends_at)
                VALUES (:n, :s, 'professional', 'trial', :t) RETURNING id"""),
        {"n": body.company_name.strip(), "s": slug, "t": datetime.now() + timedelta(days=TRIAL_DAYS)},
    ).scalar_one()
    user = dict(db.execute(
        text("""INSERT INTO users (tenant_id, email, full_name, password_hash, role)
                VALUES (:t, LOWER(:e), :n, :h, 'admin') RETURNING id, email, full_name, role"""),
        {"t": tenant_id, "e": body.email, "n": body.admin_name, "h": hash_password(body.password)},
    ).mappings().first())
    # ranking_profiles has FORCE ROW LEVEL SECURITY. On a managed database the API
    # user is the table owner but not a superuser, so the policy applies to it too:
    # name the new tenant for this transaction or the insert is rejected.
    db.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tenant_id)})
    db.execute(text("""INSERT INTO ranking_profiles (tenant_id, name, description, price_weight, lead_time_weight,
                                                      payment_terms_weight, validity_weight, reliability_weight)
                       VALUES (:t, 'Balanced', 'Default weights', 40, 20, 15, 5, 20)"""), {"t": tenant_id})
    db.commit()
    token, expires = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "expires_at": expires.isoformat(),
            "user": user, "tenant": {"id": tenant_id, "slug": slug, "plan_code": "professional", "status": "trial"}}


@router.get("/tenant")
def current_tenant(user: dict = Depends(get_current_user), db: Session = Depends(get_tenant_db)):
    """The signed-in user's company, plan, trial status and usage."""
    counts = db.execute(text("""
        SELECT (SELECT COUNT(*) FROM vendors) AS vendors, (SELECT COUNT(*) FROM quotes) AS quotes,
               (SELECT COUNT(*) FROM rfqs) AS rfqs,
               (SELECT COUNT(*) FROM extraction_logs WHERE status = 'saved') AS ai_imports
    """)).mappings().first()
    users = db.execute(text("SELECT COUNT(*) FROM users WHERE tenant_id = :t AND is_active"),
                       {"t": user["tenant_id"]}).scalar_one()
    days_left = None
    if user["tenant_status"] == "trial" and user["trial_ends_at"]:
        # Round up: a trial that ends in 13 days 23 hours still has "14 days left".
        days_left = max(math.ceil((user["trial_ends_at"] - datetime.now()).total_seconds() / 86400), 0)
    return {
        "id": user["tenant_id"], "name": user["tenant_name"], "status": user["tenant_status"],
        "trial_ends_at": user["trial_ends_at"], "trial_days_left": days_left, "trial_expired": user["trial_expired"],
        "plan": {"code": user["plan_code"], "name": user["plan_name"], "features": user["features"],
                 "max_users": user["max_users"]},
        "usage": {**counts, "users": users},
    }


@router.put("/tenant/plan")
def change_plan(body: PlanChange, admin: dict = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    """Upgrade or downgrade. Activates the subscription (payment is confirmed by the ERP's gateway)."""
    plan = db.execute(text("SELECT code, name, max_users FROM plans WHERE code = :c"),
                      {"c": body.plan_code}).mappings().first()
    if plan is None:
        raise not_found("Plan", body.plan_code)
    users = db.execute(text("SELECT COUNT(*) FROM users WHERE tenant_id = :t AND is_active"),
                       {"t": admin["tenant_id"]}).scalar_one()
    if plan["max_users"] is not None and users > plan["max_users"]:
        raise bad_request(f"{plan['name']} allows {plan['max_users']} users but you have {users} active - "
                          f"disable some users first")
    db.execute(text("""UPDATE tenants SET plan_code = :c, status = 'active', trial_ends_at = NULL,
                       plan_changed_at = CURRENT_TIMESTAMP WHERE id = :t"""),
               {"c": plan["code"], "t": admin["tenant_id"]})
    db.commit()
    return {"tenant_id": admin["tenant_id"], "plan_code": plan["code"], "status": "active"}

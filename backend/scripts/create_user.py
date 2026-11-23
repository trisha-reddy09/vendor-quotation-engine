"""Create (or reset) a user from the command line.

Usage, from the backend folder:
    python -m scripts.create_user admin@company.example "Asha Rao" admin
The password is asked for interactively (or read from the NEW_USER_PASSWORD
environment variable) so it never appears in shell history.

    python -m scripts.create_user --demo
creates one demo account per role for local development, using the password in
the DEMO_PASSWORD environment variable (default: see docs/local-setup.md).
"""

import getpass
import os
import sys

from sqlalchemy import text

from app.database import SessionLocal
from app.security import ROLES, hash_password

DEMO_USERS = [
    ("admin@vqe.local", "Asha Rao", "admin"),
    ("procurement@vqe.local", "Tanmayi Maram", "procurement"),
    ("sales@vqe.local", "Rohit Sharma", "sales"),
    ("executive@vqe.local", "Trisha Reddy", "executive"),
]
DEFAULT_DEMO_PASSWORD = "LocalDemo#2026"  # local development only


def upsert(db, email: str, name: str, role: str, password: str, tenant_id: int = 1) -> None:
    if role not in ROLES:
        raise SystemExit(f"role must be one of {', '.join(ROLES)}")
    db.execute(
        text("""INSERT INTO users (tenant_id, email, full_name, password_hash, role)
                VALUES (:t, LOWER(:e), :n, :h, :r)
                ON CONFLICT (LOWER(email)) DO UPDATE
                SET full_name = EXCLUDED.full_name, password_hash = EXCLUDED.password_hash,
                    role = EXCLUDED.role, is_active = TRUE"""),
        {"t": tenant_id, "e": email, "n": name, "h": hash_password(password), "r": role},
    )
    print(f"user {email} ({role}) ready")


def main(argv: list[str]) -> None:
    db = SessionLocal()
    try:
        if argv[:1] == ["--demo"]:
            # "or", not a getenv default: docker compose passes an empty string when unset.
            password = os.getenv("DEMO_PASSWORD") or DEFAULT_DEMO_PASSWORD
            for email, name, role in DEMO_USERS:
                upsert(db, email, name, role, password)
        elif len(argv) == 3:
            password = os.getenv("NEW_USER_PASSWORD") or getpass.getpass("Password (min 10 chars): ")
            if len(password) < 10:
                raise SystemExit("password must be at least 10 characters")
            upsert(db, argv[0], argv[1], argv[2], password)
        else:
            raise SystemExit(__doc__)
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    main(sys.argv[1:])

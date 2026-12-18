"""Apply database migrations (and optionally demo seed data).

Usage, from the backend folder:
    python -m scripts.migrate           # apply new migrations
    python -m scripts.migrate --seed    # ...and load database/seeds/*.sql

Each file in database/migrations is applied once, in file-name order, and
recorded in the schema_migrations table so it is never applied twice.
"""

import sys
from pathlib import Path

from app.database import get_connection

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS_DIR = PROJECT_ROOT / "database" / "migrations"
SEEDS_DIR = PROJECT_ROOT / "database" / "seeds"


def apply_migrations(conn) -> list[str]:
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                filename   VARCHAR(200) PRIMARY KEY,
                applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cur.execute("SELECT filename FROM schema_migrations")
        done = {row[0] for row in cur.fetchall()}

    applied = []
    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        if path.name in done:
            continue
        # One transaction per file: a broken migration leaves no half-applied changes.
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute(path.read_text(encoding="utf-8"))
                cur.execute(
                    "INSERT INTO schema_migrations (filename) VALUES (%s)", (path.name,)
                )
        applied.append(path.name)
    return applied


def apply_seeds(conn, tenant_id: int = 1) -> list[str]:
    """Demo data belongs to tenant 1. tenant_id columns default to app.tenant_id (migration 009)."""
    loaded = []
    for path in sorted(SEEDS_DIR.glob("*.sql")):
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute("SELECT set_config('app.tenant_id', %s, true)", (str(tenant_id),))
                # Run as the restricted role so row-level security scopes every
                # lookup and insert in the seed files to this tenant.
                cur.execute("SET LOCAL ROLE vqe_app")
                cur.execute(path.read_text(encoding="utf-8"))
        loaded.append(path.name)
    return loaded


def main(argv: list[str]) -> None:
    with get_connection() as conn:
        conn.autocommit = True
        applied = apply_migrations(conn)
        print("Migrations applied:", ", ".join(applied) or "none (up to date)")
        if "--seed" in argv:
            print("Seeds loaded:", ", ".join(apply_seeds(conn)) or "none")


if __name__ == "__main__":
    main(sys.argv[1:])

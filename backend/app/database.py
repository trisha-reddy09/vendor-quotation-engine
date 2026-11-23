import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(ENV_PATH)

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError(f"DATABASE_URL is not set - looked for {ENV_PATH}")

# Accept both "postgresql://" and "postgresql+psycopg://" in .env.
# SQLAlchemy always gets the psycopg3 driver; raw psycopg gets a plain URL.
PLAIN_URL = DATABASE_URL.replace("+psycopg", "")
SQLALCHEMY_URL = PLAIN_URL.replace("postgresql://", "postgresql+psycopg://", 1)


def get_connection():
    """Raw psycopg3 connection, used by the vendor and quote read code."""
    return psycopg.connect(PLAIN_URL)


engine = create_engine(SQLALCHEMY_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency for SQLAlchemy sessions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

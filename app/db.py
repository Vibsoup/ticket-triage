"""Database setup.

WHY SQLite + SQLModel: zero setup (a single file), and SQLModel lets one
class be both the database table and the validation schema, so there is
less code to explain. Switching to Postgres later only means changing
DATABASE_URL.
"""
from collections.abc import Generator

from sqlmodel import Session, SQLModel, create_engine

from app.config import get_settings

settings = get_settings()

# check_same_thread=False is needed only for SQLite, because FastAPI may
# use the same connection from different threads.
connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)


def init_db() -> None:
    # Import models so their tables are registered before create_all.
    from app import models  # noqa: F401

    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    """FastAPI dependency: one session per request, always closed."""
    with Session(engine) as session:
        yield session

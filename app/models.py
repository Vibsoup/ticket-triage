"""Database table for triaged tickets (SQLite via SQLModel).

WHY store the result: the dashboard and filters read from the DB, so the
agent doesn't pay for (or wait on) the LLM again when re-opening results.
"""
from datetime import datetime, timezone

from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Ticket(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    external_id: str | None = Field(default=None, max_length=50, index=True)  # e.g. order/ticket number
    subject: str | None = Field(default=None, max_length=200)
    body: str = Field(max_length=2000)

    category: str = Field(index=True)
    priority: str = Field(index=True)
    sentiment: str = Field(index=True)
    team: str = Field(index=True)
    reply: str
    summary: str

    source: str = "llm"  # "llm" or "rules" (fallback when no API key / LLM failed)
    attempts: int = 1    # how many LLM calls it took (shows the retry working)
    created_at: datetime = Field(default_factory=utcnow)


class TicketRead(SQLModel):
    id: int
    external_id: str | None
    subject: str | None
    body: str
    category: str
    priority: str
    sentiment: str
    team: str
    reply: str
    summary: str
    source: str
    attempts: int
    created_at: datetime


class ReplyUpdate(SQLModel):
    reply: str = Field(min_length=1, max_length=1200)

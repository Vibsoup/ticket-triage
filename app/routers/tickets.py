"""HTTP endpoints for triage, results, filters and dashboard stats."""
import csv
import io
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import ValidationError
from sqlmodel import Session, col, select

from app.config import Settings, get_settings
from app.db import get_session
from app.models import ReplyUpdate, Ticket, TicketRead
from app.schemas import CATEGORIES, PRIORITIES, SENTIMENTS, TEAMS, Category, Priority, Sentiment, Team, TicketIn
from app.security import rate_limit, require_api_key
from app.services.triage import LLMCall, make_claude_caller, triage

router = APIRouter(prefix="/api", tags=["tickets"])
write_guards = [Depends(require_api_key), Depends(rate_limit)]

MAX_CSV_BYTES = 200_000
MAX_BATCH_ROWS = 50
PARALLEL_LLM_CALLS = 5  # batch of 40 takes ~10-20s instead of ~80s; low enough to avoid API rate limits
SAMPLE_FILE = Path(__file__).resolve().parents[2] / "data" / "sample_tickets.csv"


@lru_cache
def _cached_caller(key_present: bool) -> LLMCall | None:  # build the client once, not per request
    return make_claude_caller(get_settings()) if key_present else None


def get_llm(settings: Settings = Depends(get_settings)) -> LLMCall | None:
    """Dependency so tests can swap in a fake LLM."""
    return _cached_caller(settings.anthropic_api_key is not None)


def _save(session: Session, items: list[TicketIn], llm: LLMCall | None) -> list[Ticket]:
    # LLM calls run in parallel threads; DB writes stay on this thread (SQLite sessions aren't thread-safe).
    with ThreadPoolExecutor(max_workers=PARALLEL_LLM_CALLS) as pool:
        outcomes = list(pool.map(lambda t: triage(t.subject, t.body, llm), items))
    tickets = [
        Ticket(external_id=t.external_id, subject=t.subject, body=t.body, source=o.source, attempts=o.attempts,
               **o.result.model_dump())
        for t, o in zip(items, outcomes, strict=True)
    ]
    session.add_all(tickets)
    session.commit()
    for t in tickets:
        session.refresh(t)
    return tickets


def parse_csv(raw: bytes) -> tuple[list[TicketIn], int]:
    """Accepts columns id, subject, body (header names are case-insensitive; 'text'/'message' also work)."""
    try:
        text = raw.decode("utf-8-sig")  # utf-8-sig strips the BOM Excel adds
    except UnicodeDecodeError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "CSV must be UTF-8 encoded") from exc
    reader = csv.DictReader(io.StringIO(text))
    headers = {h.strip().lower(): h for h in (reader.fieldnames or []) if h}
    body_col = next((headers[h] for h in ("body", "text", "message", "ticket") if h in headers), None)
    if body_col is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "CSV needs a 'body' column (optional: id, subject)")

    items, skipped = [], 0
    for row in reader:
        try:
            items.append(TicketIn(
                body=(row.get(body_col) or "").strip(),
                subject=(row.get(headers.get("subject", ""), "") or "").strip() or None,
                external_id=(row.get(headers.get("id", ""), "") or "").strip() or None,
            ))
        except ValidationError:
            skipped += 1  # empty or too-long body: skip the row, don't fail the whole file
        if len(items) > MAX_BATCH_ROWS:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Max {MAX_BATCH_ROWS} tickets per upload")
    if not items:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No valid tickets found in CSV")
    return items, skipped


# ---------------- triage ----------------
@router.post("/triage", response_model=TicketRead, status_code=201, dependencies=write_guards)
def triage_one(ticket: TicketIn, session: Session = Depends(get_session), llm: LLMCall | None = Depends(get_llm)):
    return _save(session, [ticket], llm)[0]


@router.post("/triage/batch", dependencies=write_guards)
async def triage_batch(
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
    llm: LLMCall | None = Depends(get_llm),
):
    raw = await file.read(MAX_CSV_BYTES + 1)
    if len(raw) > MAX_CSV_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "CSV too large (max 200 KB)")
    items, skipped = parse_csv(raw)
    from starlette.concurrency import run_in_threadpool  # don't block the event loop during LLM calls

    tickets = await run_in_threadpool(_save, session, items, llm)
    return {"tickets": [TicketRead.model_validate(t) for t in tickets], "skipped": skipped}


@router.post("/triage/samples", dependencies=write_guards)
def triage_samples(session: Session = Depends(get_session), llm: LLMCall | None = Depends(get_llm)):
    items, skipped = parse_csv(SAMPLE_FILE.read_bytes())
    return {"tickets": [TicketRead.model_validate(t) for t in _save(session, items, llm)], "skipped": skipped}


# ---------------- results + filters ----------------
class Filters:
    """Shared query filters for /tickets and /stats (so the dashboard matches the table).
    Literal types -> an invalid value like priority=P9 gets a 422, not an empty result."""

    def __init__(
        self,
        category: Category | None = None,
        priority: Priority | None = None,
        team: Team | None = None,
        sentiment: Sentiment | None = None,
        q: str | None = Query(default=None, max_length=100),
    ):
        self.category, self.priority, self.team, self.sentiment, self.q = category, priority, team, sentiment, q


def apply_filters(stmt, f: Filters):
    for column, value in ((Ticket.category, f.category), (Ticket.priority, f.priority),
                          (Ticket.team, f.team), (Ticket.sentiment, f.sentiment)):
        if value:
            stmt = stmt.where(column == value)
    if f.q:  # parameterised by SQLAlchemy -> safe from SQL injection
        stmt = stmt.where(col(Ticket.body).icontains(f.q) | col(Ticket.subject).icontains(f.q))
    return stmt

@router.get("/tickets", response_model=list[TicketRead])
def list_tickets(
    session: Session = Depends(get_session),
    filters: Filters = Depends(),
    limit: int = Query(default=200, ge=1, le=500),
):
    stmt = apply_filters(select(Ticket), filters)
    # Most urgent first (P1 < P2 alphabetically), then newest.
    stmt = stmt.order_by(col(Ticket.priority), col(Ticket.created_at).desc()).limit(limit)
    return session.exec(stmt).all()


@router.patch("/tickets/{ticket_id}", response_model=TicketRead, dependencies=write_guards)
def edit_reply(ticket_id: int, data: ReplyUpdate, session: Session = Depends(get_session)):
    ticket = session.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")
    ticket.reply = data.reply
    session.add(ticket)
    session.commit()
    session.refresh(ticket)
    return ticket


@router.delete("/tickets/{ticket_id}", status_code=204, dependencies=write_guards)
def delete_ticket(ticket_id: int, session: Session = Depends(get_session)):
    ticket = session.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")
    session.delete(ticket)
    session.commit()


@router.delete("/tickets", status_code=204, dependencies=write_guards)
def clear_tickets(session: Session = Depends(get_session)):
    for t in session.exec(select(Ticket)).all():
        session.delete(t)
    session.commit()


# ---------------- dashboard ----------------
@router.get("/stats")
def stats(session: Session = Depends(get_session), filters: Filters = Depends()):
    cols = select(Ticket.category, Ticket.priority, Ticket.team, Ticket.sentiment, Ticket.source)
    stmt = apply_filters(cols, filters)
    rows = session.exec(stmt).all()

    def count(index: int, labels: tuple[str, ...]) -> dict[str, int]:
        c = Counter(r[index] for r in rows)
        return {label: c.get(label, 0) for label in labels}  # fixed order + zeros so charts are stable

    matrix = {cat: {p: 0 for p in PRIORITIES} for cat in CATEGORIES}  # volume by category AND urgency
    for cat, pri, *_ in rows:
        matrix[cat][pri] += 1
    return {
        "total": len(rows),
        "by_source": dict(Counter(r[4] for r in rows)),
        "by_category": count(0, CATEGORIES),
        "by_priority": count(1, PRIORITIES),
        "by_team": count(2, TEAMS),
        "by_sentiment": count(3, SENTIMENTS),
        "category_by_priority": matrix,
    }


@router.get("/meta")
def meta(settings: Settings = Depends(get_settings)):
    """Allowed values for the frontend filters, so they never drift from the schema."""
    return {"categories": CATEGORIES, "priorities": PRIORITIES, "teams": TEAMS, "sentiments": SENTIMENTS,
            "ai_enabled": settings.anthropic_api_key is not None}

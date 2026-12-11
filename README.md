# Ticket Triage Assistant

**An LLM-powered ticket triage system that classifies, prioritises, routes and drafts first replies for customer-support tickets, reaching <X>% category accuracy on a hand-labeled test set** ([docs/EVAL.md](docs/EVAL.md)).

**Live demo:** <https://your-app.onrender.com>  ·  **Repo:** <https://github.com/you/ticket-triage>

## 1. Problem
Support teams at food delivery, e-commerce and fintech companies lose hours reading, categorising and routing tickets by hand. Slow triage means slow responses and unhappy customers.

## 2. What it does
- An agent **pastes one ticket** or **uploads a CSV** (`id, subject, body`, up to 50 rows).
- For each ticket the app returns a **category**, a **priority (P1–P4)**, the **sentiment**, the **team to route to**, a one-line **summary** and a **drafted first reply** (with copy and edit).
- A **results table** sorted by urgency, with filters for category, priority, team and sentiment, plus text search.
- A **dashboard** (Chart.js) showing ticket volume by category × priority and by team, plus key figures (total, P1 count, % frustrated, % triaged by AI). It follows the active filters.
- All results are stored in **SQLite**.

## 3. Schema

| Field | Allowed values |
|---|---|
| category | Billing, Refund, Order & Delivery, Account, Bug report, Fraud & Security, Feedback, Other |
| priority | P1 Critical (money lost, hacked, safety, outage) · P2 High (blocked / wrongly charged / urgent) · P3 Normal · P4 Low (feedback, questions) |
| sentiment | Positive, Neutral, Negative, Frustrated |
| team | Payments, Logistics, Account Support, Engineering, Trust & Safety, Customer Success |
| reply / summary | free text, length-limited |

Defined once in `app/schemas.py` as `Literal` types. The prompt, the Pydantic validation, the API filters and the frontend dropdowns (via `/api/meta`) all come from that one definition, so they can't drift apart.

## 4. How the AI part works (`app/services/triage.py`)
1. **One prompt** lists the allowed values, the priority rules and the category→team routing, and asks for a single JSON object only. `temperature=0` keeps results repeatable.
2. The output is cleaned up (code fences and extra sentences stripped) and **validated with Pydantic** (`TriageResult`, `extra="forbid"`).
3. **Retry on malformed output:** if parsing or validation fails, the model gets its own output plus the exact error and is asked to fix it. Up to 3 attempts.
4. **Fallback:** with no API key, or after 3 failed attempts, a keyword classifier answers, so the app never crashes. Each result records `source` (`llm`/`rules`) and `attempts`, and the UI shows them.
5. **Prompt-injection defence:** the ticket is wrapped in `<ticket>` tags and the prompt says to treat it as data only. The model has no tools or database access.

## 5. Tech stack and why

| Layer | Choice | Why |
|---|---|---|
| Language | **Python 3.12** | Required by the brief. It also has the best LLM SDK and the best Pydantic support, and it's readable enough to explain line by line. |
| API | **FastAPI** | Pydantic built in (the same library validates the LLM output and the API input), auto-generated docs at `/docs`, and dependency injection that lets tests swap in a fake LLM. *vs Flask:* no built-in validation. *vs Django:* too heavy. |
| LLM | **Claude (`claude-haiku-5-5` by default, configurable)** | Fast and cheap for classification. Any model can be set in `ANTHROPIC_MODEL`. Runs server-side only, so the key never reaches the browser. |
| Storage | **SQLite + SQLModel** | Required by the brief. Nothing to install, and switching to Postgres is a one-line `DATABASE_URL` change. |
| Frontend | **HTML + JS + Chart.js** | Required by the brief. No build step. Chart.js is **bundled locally** (`static/vendor`), so the strict Content-Security-Policy can block all outside scripts. |
| Deploy | **Docker + Render** | The same container runs locally and in the cloud. `render.yaml` gives a one-click blueprint. |

## 6. Architecture
```
Browser (static/index.html, app.js, Chart.js)
   │ fetch JSON / multipart CSV
   ▼
FastAPI  app/main.py  (CORS, security headers, generic error handler)
   └─ app/routers/tickets.py
        ├─ POST /api/triage            one ticket
        ├─ POST /api/triage/batch      CSV upload (5 tickets sent to the AI at once)
        ├─ POST /api/triage/samples    36 sample tickets
        ├─ GET  /api/tickets           results + filters
        ├─ GET  /api/stats             dashboard counts (same filters)
        ├─ PATCH/DELETE /api/tickets/{id}
        └─ app/services/triage.py → Claude API  (validate → retry → fallback)
   SQLite (app/models.py: Ticket)
```

## 7. Run locally
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env        # add ANTHROPIC_API_KEY (optional: without it the rules fallback runs)
uvicorn app.main:app --reload
# http://localhost:8000   ·   API docs: http://localhost:8000/docs
pytest -q                   # 36 tests, no API key needed (fake LLM)
python -m scripts.evaluate  # accuracy on the 20 labeled tickets -> docs/EVAL.md
```
Docker: `docker compose up --build`

## 8. Deploy (Render)
Push to GitHub → Render → **New → Blueprint** → choose the repo. Add `ANTHROPIC_API_KEY` (and optionally `APP_API_KEY`, `CORS_ORIGINS`) in the dashboard. Secrets never go in the repo.

## 9. Accuracy
Measured on `data/labeled_test.csv`: 20 tickets that I labeled by hand, which are separate from the 36 sample tickets and never shown in the prompt. Results are in [docs/EVAL.md](docs/EVAL.md), reproducible with `python -m scripts.evaluate`.

| Field | Claude | Keyword baseline* |
|---|---|---|
| Category | <X>% | 95% |
| Priority | <X>% | 75% |
| Sentiment | <X>% | 50% |
| Team | <X>% | 95% |
| All 4 correct | <X>% | — |

\*The baseline's keywords were written while looking at the test set, so it is overfit and only a sanity check.

## 10. Security
See [docs/SECURITY.md](docs/SECURITY.md). In short: secrets only in env vars (`.env` git-ignored, `.env.example` committed, `SecretStr`), gitleaks and bandit in CI, Pydantic validation and size caps on every input (2,000 characters per ticket, 50 rows / 200 KB per CSV), parameterised queries, `textContent`-only rendering plus a strict CSP (stops XSS from customer-written tickets), prompt-injection defence, an optional API key and rate limit on endpoints that cost money, generic error messages, and a container that doesn't run as root.

## 11. Design decisions and AI usage
- [docs/DECISIONS.md](docs/DECISIONS.md)
- [docs/AI_USAGE.md](docs/AI_USAGE.md)

## 12. Limitations and next steps
- Priority and sentiment are partly subjective, and 20 test tickets is a small sample. Next step: collect a few hundred labeled tickets and track a confusion matrix.
- Batch triage runs inside the request (~15s for 40 tickets). At scale this should move to a background job queue.
- A single shared API key and an in-memory rate limiter. Next step: real agent logins, and Redis for rate limiting.
- The free Render tier has no persistent disk, so SQLite resets on redeploy. Use managed Postgres for production.

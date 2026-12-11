# AI usage log

I built this with Claude as a pair programmer. Below is what AI generated, what I reviewed, and what I changed myself.

| # | What AI helped with | Files | What I checked / changed | Why |
|---|---|---|---|---|
| 1 | Base template (FastAPI, SQLModel, security headers, CI, Docker) | whole repo | Prepared and read through before the event | Saves setup time |
| 2 | Schema + triage prompt | `schemas.py`, `services/triage.py` | Chose the categories and teams to cover food, e-commerce and fintech; wrote the priority rules | Domain decisions are mine |
| 3 | 36 sample tickets | `data/sample_tickets.csv` | Checked they cover every category, priority and sentiment, plus tricky cases (ALL CAPS, allergy, phishing) | Brief: "generate with AI" |
| 4 | 20 test tickets | `data/labeled_test.csv` | **Reviewed every label myself and changed: <list any you changed>** | Brief: "hand-labeled" |
| 5 | Endpoints, CSV parsing | `routers/tickets.py` | <e.g. checked size limits, tested an Excel CSV export> | |
| 6 | Frontend + Chart.js | `static/` | <e.g. checked textContent is used everywhere> | XSS |

## Improvements over the first AI output
1. **Keyword fallback order:** the first version matched "order" before "crash", so "App crashes on checkout"-type tickets went to Logistics, and "ordering is faster now" (praise) was classed as a delivery issue. I put the more specific categories first.
2. **Dashboard follows filters:** the first version of `/api/stats` ignored the filters, so the charts didn't match the table. I moved the filters into a shared `Filters` dependency.
3. **Honest baseline:** I noticed the keyword list had been tuned while looking at the test set, so its accuracy is overfit. I added a warning to the eval report instead of presenting it as a real result.
4. <your own: e.g. "Tightened the priority rule for allergy tickets to P1 after the eval showed …">
5. <your own>

## Checklist applied to every AI suggestion
- Input validated (type, length, allowed values)? Not-found and error cases handled?
- No secrets, hard-coded keys or debug flags?
- No `innerHTML`, string-built SQL, `eval`?
- Is there a test for it?

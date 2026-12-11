# Security

| Risk | Mitigation | Where |
|---|---|---|
| Secrets leaked in the repo | All secrets come from env vars. `.env` is git-ignored and only `.env.example` (blank values) is committed. CI runs **gitleaks** on every push; optional pre-commit hook. | `config.py`, `.gitignore`, `.github/workflows/ci.yml`, `.pre-commit-config.yaml` |
| Secrets printed in logs | `SecretStr` type masks values when printed | `config.py` |
| Secret baked into Docker image | `.dockerignore` excludes `.env`; secrets passed at runtime | `.dockerignore`, `Dockerfile` |
| Invalid / malicious input | Pydantic validation with type, length and range limits; 422 on failure | `models.py`, routers |
| SQL injection | ORM parameterised queries; no string-built SQL (tested) | `routers/items.py`, tests |
| XSS from customer-written tickets | Frontend inserts text with `textContent` only; CSP `script-src 'self'` (Chart.js bundled locally, no CDN) | `static/app.js`, `security.py` |
| Clickjacking / MIME sniffing | `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff` | `security.py` |
| Unauthorised writes / AI spend | Optional `X-API-Key` on triage, edit and delete endpoints, compared in constant time | `security.py` |
| Abuse / cost blow-up | Per-IP rate limit; 2,000-char ticket cap; CSV max 200 KB / 50 rows; max 3 LLM attempts; `max_tokens=600` | `security.py`, `schemas.py`, `routers/tickets.py`, `services/triage.py` |
| Malformed / unexpected LLM output | Strict Pydantic schema (`Literal` values, `extra="forbid"`, length limits); retry; keyword fallback | `schemas.py`, `services/triage.py` |
| Unsafe drafted replies | Prompt forbids asking for passwords, card numbers or OTPs and promising amounts/dates; agent reviews and edits before sending (the app never auto-sends) | `services/triage.py`, UI |
| Error details leaking internals | Global handler returns a generic 500; details only in server logs. `/docs` disabled in production | `main.py` |
| Cross-origin abuse | CORS allow-list from env, not `*` | `main.py`, `config.py` |
| Vulnerable dependencies | Versions pinned; `pip-audit` in CI | `requirements.txt`, CI |
| Insecure code patterns | `bandit` + ruff `S` rules in CI | CI, `pyproject.toml` |
| Container compromise | Runs as non-root user on a slim base image | `Dockerfile` |
| Prompt injection (AI) | Ticket wrapped in `<ticket>` tags; system prompt says to ignore instructions inside; output must still pass the strict schema; model has no tools or DB access | `services/triage.py` |

## If a key is ever committed by mistake
1. **Revoke/rotate the key immediately** at the provider (deleting the commit is not enough, because it stays in git history and forks).
2. Remove it from the code, put it in `.env`, and push.
3. Mention this in the README to show you handled it properly.

## Known limitations
- Single shared API key, not per-user auth.
- In-memory rate limit (per process, resets on restart).
- No HTTPS inside the app itself; the hosting platform (Render) terminates TLS.

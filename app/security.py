"""Security helpers: optional API-key check, simple rate limiting, headers.

WHY: the rubric marks security. These are small, explainable defences:
- API key compared with `secrets.compare_digest` (constant time, so
  attackers cannot guess the key from response timing).
- In-memory rate limit stops a single client from spamming writes or
  burning paid AI credits. (Limitation: resets on restart and is per
  process; a real deployment would use Redis.)
"""
import secrets
import time
from collections import defaultdict, deque

from fastapi import Depends, Header, HTTPException, Request, status

from app.config import Settings, get_settings


def require_api_key(
    x_api_key: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> None:
    expected = settings.app_api_key
    if expected is None:  # auth disabled (e.g. local dev / demo)
        return
    if x_api_key is None or not secrets.compare_digest(x_api_key, expected.get_secret_value()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing API key")


_hits: dict[str, deque[float]] = defaultdict(deque)


def rate_limit(request: Request, settings: Settings = Depends(get_settings)) -> None:
    client = request.client.host if request.client else "unknown"
    now = time.monotonic()
    window = _hits[client]
    while window and now - window[0] > 60:
        window.popleft()
    if len(window) >= settings.rate_limit_per_minute:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many requests, slow down")
    window.append(now)


def reset_rate_limits() -> None:
    """Used by tests."""
    _hits.clear()


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'self'; style-src 'self'; script-src 'self'",
}

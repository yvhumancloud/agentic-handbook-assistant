"""Password login with server-side sessions held in an HttpOnly cookie."""
import secrets
import time
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request

from . import hr
from .db import q, verify_password

COOKIE = "session"
SESSION_HOURS = 8
MAX_FAILURES, WINDOW_SECONDS = 5, 300
_failures: dict[str, list[float]] = {}  # ponytail: per-process memory; use a shared store if run with several workers


def login(email: str, password: str) -> str:
    """Return a new session token, or raise 401/429. The same error covers unknown email and wrong password."""
    email = email.strip().lower()
    recent = [t for t in _failures.get(email, []) if time.time() - t < WINDOW_SECONDS]
    if len(recent) >= MAX_FAILURES:
        raise HTTPException(429, "Too many failed attempts. Try again in a few minutes.")
    rows = q("SELECT id, password_hash FROM users WHERE email = ? AND active = 1", email)
    if not rows or not verify_password(password, rows[0]["password_hash"]):
        _failures[email] = [*recent, time.time()]
        raise HTTPException(401, "Wrong email or password.")
    _failures.pop(email, None)
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)
    q("DELETE FROM sessions WHERE expires < ?", datetime.now(timezone.utc).isoformat())
    q("INSERT INTO sessions (token, user_id, expires) VALUES (?, ?, ?)", token, rows[0]["id"], expires.isoformat())
    return token


def logout(token: str | None):
    q("DELETE FROM sessions WHERE token = ?", token or "")


def current_user(request: Request) -> dict:
    """FastAPI dependency: the signed-in, active user, or 401."""
    rows = q("SELECT user_id FROM sessions WHERE token = ? AND expires > ?",
             request.cookies.get(COOKIE, ""), datetime.now(timezone.utc).isoformat())
    viewer = hr.user(rows[0]["user_id"]) if rows else None
    if not viewer or not viewer["active"]:
        raise HTTPException(401, "Please sign in.")
    return viewer

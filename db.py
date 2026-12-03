"""SQLite store for the HR portal: users and leave requests. Created and seeded on first use.

All business rules for leave live here, so the chat tools and the portal pages cannot disagree.
"""
import os
import sqlite3
from datetime import date, timedelta
from pathlib import Path

PATH = os.getenv("HR_DB") or str(Path(__file__).parent / "hr.db")
KINDS = ("PTO", "Sick")
HOLIDAYS = {(1, 1): "New Year's Day", (1, 26): "Republic Day", (8, 15): "Independence Day",
            (10, 2): "Gandhi Jayanti", (12, 25): "Christmas Day"}

USERS = [
    ("E101", "Rohan Mehta", "employee", "Engineering"),
    ("E102", "Asha Rao", "employee", "Engineering"),
    ("E103", "Vikram Nair", "employee", "Sales"),
    ("E104", "Meera Iyer", "employee", "Design"),
    ("E105", "Kabir Shah", "employee", "Support"),
    ("E106", "Ananya Das", "employee", "Marketing"),
    ("H001", "Neha Kapoor", "hr", "People"),
    ("H002", "Arjun Singh", "hr", "People"),
]
# ponytail: seed dates are fixed in 2026, so "taken this year" reads 0 from 2027. Reseed with new dates then.
REQUESTS = [  # employee, start, end, kind, status, decided_by
    ("E101", "2026-02-09", "2026-02-13", "PTO", "approved", "H001"),
    ("E101", "2026-08-03", "2026-08-07", "PTO", "approved", "H002"),
    ("E102", "2026-03-02", "2026-03-06", "PTO", "approved", "H001"),
    ("E102", "2026-07-13", "2026-07-17", "PTO", "approved", "H001"),
    ("E102", "2026-10-05", "2026-10-06", "PTO", "approved", "H002"),
    ("E102", "2026-05-11", "2026-05-13", "Sick", "approved", "H001"),
    ("E103", "2026-06-01", "2026-06-19", "PTO", "approved", "H002"),
    ("E103", "2026-12-28", "2026-12-31", "PTO", "pending", None),
    ("E104", "2026-04-20", "2026-04-21", "Sick", "approved", "H001"),
    ("E104", "2026-11-02", "2026-11-04", "PTO", "rejected", "H002"),
    ("E105", "2026-12-14", "2026-12-18", "PTO", "pending", None),
    ("E106", "2026-09-07", "2026-09-11", "PTO", "approved", "H001"),
]


def q(sql: str, *args) -> list[dict]:
    con = sqlite3.connect(PATH)
    con.row_factory = sqlite3.Row
    try:
        with con:
            return [dict(r) for r in con.execute(sql, args).fetchall()]
    finally:
        con.close()


def init():
    q("CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, name TEXT, role TEXT, team TEXT)")
    q("""CREATE TABLE IF NOT EXISTS leave_requests (
           id INTEGER PRIMARY KEY, employee_id TEXT REFERENCES users(id), start TEXT, end TEXT,
           kind TEXT, status TEXT, decided_by TEXT)""")
    if not q("SELECT 1 FROM users LIMIT 1"):
        for u in USERS:
            q("INSERT INTO users VALUES (?, ?, ?, ?)", *u)
        for r in REQUESTS:
            q("INSERT INTO leave_requests (employee_id, start, end, kind, status, decided_by) VALUES (?, ?, ?, ?, ?, ?)", *r)


def user(user_id: str) -> dict | None:
    rows = q("SELECT * FROM users WHERE id = ?", user_id)
    return rows[0] if rows else None


def working_days(start: str, end: str) -> int:
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    return sum(
        1 for i in range((b - a).days + 1)
        if (d := a + timedelta(days=i)).weekday() < 5 and (d.month, d.day) not in HOLIDAYS
    )


def taken(employee_id: str, kind: str, year: int | None = None) -> int:
    """Working days of approved leave of one kind that start in the given year."""
    rows = q("SELECT start, end FROM leave_requests WHERE employee_id = ? AND kind = ? AND status = 'approved' "
             "AND start LIKE ?", employee_id, kind, f"{year or date.today().year}-%")
    return sum(working_days(r["start"], r["end"]) for r in rows)


def describe(r: dict) -> str:
    return f"#{r['id']} {r['kind']} {r['start']} to {r['end']} ({working_days(r['start'], r['end'])} working days)"


def create_draft(employee_id: str, start: str, end: str, kind: str = "PTO") -> dict:
    """Validate and store a draft. Raises ValueError with a message the user can read."""
    try:
        a, b = date.fromisoformat(start), date.fromisoformat(end)
    except ValueError:
        raise ValueError("dates must be in YYYY-MM-DD format") from None
    kind = next((k for k in KINDS if k.lower() == kind.lower()), None)
    if not kind:
        raise ValueError(f"leave type must be one of {', '.join(KINDS)}")
    if b < a:
        raise ValueError("the end date is before the start date")
    if working_days(start, end) == 0:
        raise ValueError("those dates contain no working days")
    clash = q("SELECT * FROM leave_requests WHERE employee_id = ? AND status != 'rejected' AND start <= ? AND end >= ?",
              employee_id, end, start)
    if clash:
        raise ValueError(f"it overlaps your existing request {describe(clash[0])}, which is {clash[0]['status']}")
    return q("INSERT INTO leave_requests (employee_id, start, end, kind, status) VALUES (?, ?, ?, ?, 'draft') RETURNING *",
             employee_id, start, end, kind)[0]


def submit(request_id: int, employee_id: str):
    q("UPDATE leave_requests SET status = 'pending' WHERE id = ? AND employee_id = ? AND status = 'draft'", request_id, employee_id)


def discard(request_id: int, employee_id: str):
    q("DELETE FROM leave_requests WHERE id = ? AND employee_id = ? AND status = 'draft'", request_id, employee_id)


def decide(request_id: int, hr_id: str, decision: str) -> dict:
    """Approve or reject a pending request. Only HR users can decide."""
    status = {"approve": "approved", "approved": "approved", "reject": "rejected", "rejected": "rejected"}.get(decision.strip().lower())
    if (user(hr_id) or {}).get("role") != "hr":
        raise ValueError("only HR can decide leave requests")
    if not status:
        raise ValueError("decision must be 'approve' or 'reject'")
    rows = q("UPDATE leave_requests SET status = ?, decided_by = ? WHERE id = ? AND status = 'pending' RETURNING *",
             status, hr_id, request_id)
    if not rows:
        raise ValueError(f"request #{request_id} is not pending")
    return rows[0]


init()

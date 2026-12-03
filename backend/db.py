"""SQLite connection, schema, password hashing and seed data. Created and seeded on first use."""
import hashlib
import os
import secrets
import sqlite3
from pathlib import Path

PATH = os.getenv("HR_DB") or str(Path(__file__).parent / "hr.db")
DEMO_PASSWORD = "demo1234"  # every seeded account uses this; shown on the login page

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('employee', 'manager', 'hr', 'admin')),
    team TEXT NOT NULL, manager_id TEXT REFERENCES users(id), active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), expires TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS leave_requests (
    id INTEGER PRIMARY KEY, employee_id TEXT NOT NULL REFERENCES users(id), start TEXT NOT NULL, end TEXT NOT NULL,
    kind TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '', decided_by TEXT REFERENCES users(id),
    status TEXT NOT NULL CHECK (status IN ('draft', 'pending', 'approved', 'rejected', 'cancelled')));
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY, user_id TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL,
    rating TEXT NOT NULL CHECK (rating IN ('up', 'down')), at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
"""

USERS = [  # id, name, role, team, manager
    ("A001", "Dev Malhotra", "admin", "IT", None),
    ("H001", "Neha Kapoor", "hr", "People", None),
    ("H002", "Arjun Singh", "hr", "People", None),
    ("M201", "Priya Menon", "manager", "Engineering", None),
    ("M202", "Sanjay Gupta", "manager", "Sales", None),
    ("M203", "Farah Khan", "manager", "Operations", None),
    ("E101", "Rohan Mehta", "employee", "Engineering", "M201"),
    ("E102", "Asha Rao", "employee", "Engineering", "M201"),
    ("E103", "Vikram Nair", "employee", "Sales", "M202"),
    ("E104", "Meera Iyer", "employee", "Operations", "M203"),
    ("E105", "Kabir Shah", "employee", "Operations", "M203"),
    ("E106", "Ananya Das", "employee", "Sales", "M202"),
    ("E107", "Ishaan Verma", "employee", "Engineering", "M201"),
    ("E108", "Tara Joshi", "employee", "Sales", "M202"),
]
# ponytail: seed dates are fixed in 2026, so "taken this year" reads 0 from 2027. Reseed with new dates then.
REQUESTS = [  # employee, start, end, kind, status, decided_by, reason
    ("E101", "2026-02-09", "2026-02-13", "PTO", "approved", "M201", "Family trip"),
    ("E101", "2026-08-03", "2026-08-07", "PTO", "approved", "M201", "Trekking"),
    ("E102", "2026-03-02", "2026-03-06", "PTO", "approved", "M201", "Wedding"),
    ("E102", "2026-07-13", "2026-07-17", "PTO", "approved", "H001", "Holiday"),
    ("E102", "2026-10-05", "2026-10-06", "PTO", "approved", "M201", "Personal"),
    ("E102", "2026-05-11", "2026-05-13", "Sick", "approved", "H001", "Flu"),
    ("E103", "2026-06-01", "2026-06-19", "PTO", "approved", "M202", "Long vacation"),
    ("E103", "2026-12-28", "2026-12-31", "PTO", "pending", None, "Year-end break"),
    ("E104", "2026-04-20", "2026-04-21", "Sick", "approved", "M203", "Migraine"),
    ("E104", "2026-11-02", "2026-11-04", "PTO", "rejected", "M203", "Release week clash"),
    ("E105", "2026-12-14", "2026-12-18", "PTO", "pending", None, "Visiting parents"),
    ("E106", "2026-09-07", "2026-09-11", "PTO", "approved", "M202", "Festival"),
    ("M201", "2026-06-22", "2026-06-26", "PTO", "approved", "H001", "Summer break"),
    ("M202", "2026-12-21", "2026-12-24", "PTO", "pending", None, "Christmas week"),
]


def q(sql: str, *args) -> list[dict]:
    con = sqlite3.connect(PATH)
    con.row_factory = sqlite3.Row
    try:
        with con:
            return [dict(r) for r in con.execute(sql, args).fetchall()]
    finally:
        con.close()


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt = bytes.fromhex(stored.partition("$")[0])
    return secrets.compare_digest(hash_password(password, salt), stored)


def email_for(name: str) -> str:
    return name.lower().replace(" ", ".") + "@example.com"


def init():
    con = sqlite3.connect(PATH)
    con.executescript(SCHEMA)
    con.close()
    if q("SELECT 1 FROM users LIMIT 1"):
        return
    password = hash_password(DEMO_PASSWORD)
    for id_, name, role, team, manager in USERS:
        q("INSERT INTO users (id, name, email, password_hash, role, team, manager_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
          id_, name, email_for(name), password, role, team, manager)
    for r in REQUESTS:
        q("INSERT INTO leave_requests (employee_id, start, end, kind, status, decided_by, reason) VALUES (?, ?, ?, ?, ?, ?, ?)", *r)


init()

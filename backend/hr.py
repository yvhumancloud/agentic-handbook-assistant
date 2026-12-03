"""HR business rules and access control.

Every function takes the signed-in user (`viewer`) and decides what they may see or do.
The web API and the AI assistant's tools both go through this module, so they cannot disagree.

    employee  own data
    manager   own data + direct reports; decides reports' leave
    hr        everyone; decides anyone's leave
    admin     everything hr can + manages user accounts

Nobody decides their own leave. ValueError = bad input, PermissionError = not allowed.
"""
from datetime import date, timedelta

from .db import DEMO_PASSWORD, email_for, hash_password, q

ROLES = ("employee", "manager", "hr", "admin")
KINDS = ("PTO", "Sick")
HOLIDAYS = {(1, 1): "New Year's Day", (1, 26): "Republic Day", (8, 15): "Independence Day",
            (10, 2): "Gandhi Jayanti", (12, 25): "Christmas Day"}
PUBLIC = "id, name, email, role, team, manager_id, active"  # never select password_hash for output


def user(user_id: str) -> dict | None:
    rows = q(f"SELECT {PUBLIC} FROM users WHERE id = ?", user_id)
    return rows[0] if rows else None


def sees_all(viewer: dict) -> bool:
    return viewer["role"] in ("hr", "admin")


def visible_ids(viewer: dict) -> set[str]:
    if sees_all(viewer):
        return {u["id"] for u in q("SELECT id FROM users")}
    reports = q("SELECT id FROM users WHERE manager_id = ?", viewer["id"]) if viewer["role"] == "manager" else []
    return {viewer["id"], *(u["id"] for u in reports)}


def can_decide(viewer: dict, request: dict) -> bool:
    if request["employee_id"] == viewer["id"] or request["status"] != "pending":
        return False
    return sees_all(viewer) or (viewer["role"] == "manager" and request["employee_id"] in visible_ids(viewer))


# --- calendar -------------------------------------------------------------

def holidays(year: int) -> list[dict]:
    return [{"date": date(year, m, d).isoformat(), "name": name} for (m, d), name in HOLIDAYS.items()]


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


# --- people ---------------------------------------------------------------

def people(viewer: dict) -> list[dict]:
    names = {u["id"]: u["name"] for u in q("SELECT id, name FROM users")}
    ids = visible_ids(viewer)
    return [
        {**u, "manager": names.get(u["manager_id"]), "pto_taken": taken(u["id"], "PTO"), "sick_taken": taken(u["id"], "Sick")}
        for u in q(f"SELECT {PUBLIC} FROM users ORDER BY role != 'employee' DESC, id") if u["id"] in ids
    ]


def time_off(viewer: dict, employee_id: str) -> dict:
    if employee_id not in visible_ids(viewer):
        raise PermissionError(f"you are not allowed to see {employee_id}'s records")
    return {**user(employee_id), "pto_taken": taken(employee_id, "PTO"), "sick_taken": taken(employee_id, "Sick")}


# --- leave ----------------------------------------------------------------

def _requests(viewer: dict, where: str, *args) -> list[dict]:
    rows = q("SELECT r.*, u.name, u.team, d.name AS decided_by_name FROM leave_requests r "
             "JOIN users u ON u.id = r.employee_id LEFT JOIN users d ON d.id = r.decided_by "
             f"WHERE {where} ORDER BY r.start DESC", *args)
    ids = visible_ids(viewer)
    return [{**r, "days": working_days(r["start"], r["end"]), "can_decide": can_decide(viewer, r)}
            for r in rows if r["employee_id"] in ids]


def my_requests(viewer: dict) -> list[dict]:
    return _requests(viewer, "r.employee_id = ?", viewer["id"])


def others_requests(viewer: dict) -> list[dict]:
    """Requests of everyone the viewer may see, except their own. Drafts stay private to their author."""
    return _requests(viewer, "r.employee_id != ? AND r.status != 'draft'", viewer["id"])


def pending_for(viewer: dict) -> list[dict]:
    return [r for r in others_requests(viewer) if r["can_decide"]]


def create_request(viewer: dict, start: str, end: str, kind: str = "PTO", reason: str = "", status: str = "pending") -> dict:
    """Create the viewer's own request. status is 'draft' (from chat) or 'pending' (from the form)."""
    try:
        a, b = date.fromisoformat(start), date.fromisoformat(end)
    except (TypeError, ValueError):
        raise ValueError("dates must be in YYYY-MM-DD format") from None
    kind = next((k for k in KINDS if k.lower() == str(kind).lower()), None)
    if not kind:
        raise ValueError(f"leave type must be one of {', '.join(KINDS)}")
    if status not in ("draft", "pending"):
        raise ValueError("a new request is either a draft or pending")
    if b < a:
        raise ValueError("the end date is before the start date")
    if working_days(start, end) == 0:
        raise ValueError("those dates contain no working days")
    clash = q("SELECT * FROM leave_requests WHERE employee_id = ? AND status NOT IN ('rejected', 'cancelled') "
              "AND start <= ? AND end >= ?", viewer["id"], end, start)
    if clash:
        raise ValueError(f"it overlaps your existing request {describe(clash[0])}, which is {clash[0]['status']}")
    return q("INSERT INTO leave_requests (employee_id, start, end, kind, reason, status) VALUES (?, ?, ?, ?, ?, ?) RETURNING *",
             viewer["id"], start, end, kind, str(reason)[:200], status)[0]


def submit(viewer: dict, request_id: int) -> dict:
    rows = q("UPDATE leave_requests SET status = 'pending' WHERE id = ? AND employee_id = ? AND status = 'draft' RETURNING *",
             request_id, viewer["id"])
    if not rows:
        raise ValueError(f"you have no draft request #{request_id}")
    return rows[0]


def cancel(viewer: dict, request_id: int) -> dict:
    """Withdraw your own request before it is decided."""
    rows = q("UPDATE leave_requests SET status = 'cancelled' WHERE id = ? AND employee_id = ? "
             "AND status IN ('draft', 'pending') RETURNING *", request_id, viewer["id"])
    if not rows:
        raise ValueError(f"you have no open request #{request_id}")
    return rows[0]


def decide(viewer: dict, request_id: int, decision: str) -> dict:
    status = {"approve": "approved", "approved": "approved", "reject": "rejected", "rejected": "rejected"}.get(str(decision).strip().lower())
    if not status:
        raise ValueError("decision must be 'approve' or 'reject'")
    rows = q("SELECT * FROM leave_requests WHERE id = ?", request_id)
    if not rows or rows[0]["employee_id"] not in visible_ids(viewer):
        raise ValueError(f"there is no request #{request_id}")  # same answer whether hidden or missing
    if rows[0]["employee_id"] == viewer["id"]:
        raise PermissionError("you cannot decide your own leave request")
    if rows[0]["status"] != "pending":
        raise ValueError(f"request #{request_id} is not pending")
    if not can_decide(viewer, rows[0]):
        raise PermissionError("only the employee's manager, HR or an admin can decide a leave request")
    return q("UPDATE leave_requests SET status = ?, decided_by = ? WHERE id = ? AND status = 'pending' RETURNING *",
             status, viewer["id"], request_id)[0]


def dashboard(viewer: dict) -> dict:
    today = date.today().isoformat()
    mine = my_requests(viewer)
    others = others_requests(viewer)
    return {
        "pto_taken": taken(viewer["id"], "PTO"), "sick_taken": taken(viewer["id"], "Sick"),
        "my_open": [r for r in mine if r["status"] in ("draft", "pending")],
        "my_upcoming": [r for r in mine if r["status"] == "approved" and r["end"] >= today],
        "to_decide": len([r for r in others if r["can_decide"]]),
        "people": len(visible_ids(viewer)),
        "away_today": [r["name"] for r in others if r["status"] == "approved" and r["start"] <= today <= r["end"]],
        "next_holiday": next((h for y in (date.today().year, date.today().year + 1) for h in holidays(y) if h["date"] >= today), None),
    }


# --- admin ----------------------------------------------------------------

def _check_account(role, manager_id):
    if role not in ROLES:
        raise ValueError(f"role must be one of {', '.join(ROLES)}")
    if manager_id and (user(manager_id) or {}).get("role") != "manager":
        raise ValueError("manager_id must be the id of a user whose role is manager")


def create_user(viewer: dict, name: str, role: str, team: str, manager_id: str | None = None) -> dict:
    if viewer["role"] != "admin":
        raise PermissionError("only an admin can create users")
    name, team, manager_id = name.strip(), team.strip(), manager_id or None
    if not name or not team:
        raise ValueError("name and team are required")
    _check_account(role, manager_id)
    if q("SELECT 1 FROM users WHERE email = ?", email_for(name)):
        raise ValueError(f"a user with the email {email_for(name)} already exists")
    prefix = role[0].upper()
    numbers = [int(u["id"][1:]) for u in q("SELECT id FROM users WHERE id LIKE ?", prefix + "%")]
    new_id = f"{prefix}{max(numbers, default=100) + 1:03d}"
    q("INSERT INTO users (id, name, email, password_hash, role, team, manager_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
      new_id, name, email_for(name), hash_password(DEMO_PASSWORD), role, team, manager_id)
    return user(new_id)


def update_user(viewer: dict, user_id: str, role: str, team: str, manager_id: str | None, active: bool) -> dict:
    if viewer["role"] != "admin":
        raise PermissionError("only an admin can change users")
    if not user(user_id):
        raise ValueError(f"there is no user {user_id}")
    manager_id = manager_id or None
    _check_account(role, manager_id)
    if manager_id == user_id:
        raise ValueError("a user cannot be their own manager")
    if user_id == viewer["id"] and (role != "admin" or not active):
        raise ValueError("you cannot remove your own admin access")
    q("UPDATE users SET role = ?, team = ?, manager_id = ?, active = ? WHERE id = ?", role, team.strip(), manager_id, int(active), user_id)
    if not active:
        q("DELETE FROM sessions WHERE user_id = ?", user_id)
    return user(user_id)

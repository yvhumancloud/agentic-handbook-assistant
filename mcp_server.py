"""MCP server exposing the assistant's tools over stdio.

The agent never imports these functions: it connects as an MCP client and
discovers them at runtime from their names, descriptions and schemas.
Every tool returns a JSON list of evidence items: {source, text, score?}.

Identity comes from the HR_USER environment variable set by the portal, never
from tool arguments, so the model cannot act as someone else. HR-only tools are
not even registered for employees.
"""
import json
import os
import sys
from datetime import date

from mcp.server.fastmcp import FastMCP

import db
from ingest import get_store, ingest

ME = db.user(os.getenv("HR_USER", ""))
if not ME:
    sys.exit("HR_USER must be set to a known user id")

mcp = FastMCP("handbook-hr", log_level="WARNING")
store = get_store()
if not store.get(limit=1)["ids"]:
    ingest()


def item(source: str, text: str) -> str:
    return json.dumps([{"source": f"HR portal › {source}", "text": text}])


def hr_only(fn):
    return mcp.tool()(fn) if ME["role"] == "hr" else fn


def time_off(u: dict, subject: str) -> str:
    return (f"{subject} taken {db.taken(u['id'], 'PTO')} PTO days and {db.taken(u['id'], 'Sick')} sick days "
            f"this year ({date.today().year}).")


@mcp.tool()
def search_handbook(query: str, k: int = 3) -> str:
    """Search GitLab's public handbook for policy text on time off, leave, expenses, travel, passwords,
    onboarding and remote work. Returns the most similar passages with a similarity score."""
    hits = store.similarity_search_with_relevance_scores(query, k=k)
    return json.dumps([
        {"source": " › ".join(filter(None, [d.metadata["source"], d.metadata.get("section"), d.metadata.get("subsection")])),
         "score": round(score, 3), "text": d.page_content}
        for d, score in hits
    ])


@mcp.tool()
def get_my_time_off() -> str:
    """Look up how many PTO days and sick days the signed-in user has taken this year."""
    return item("time off", time_off(ME, f"You ({ME['name']}, {ME['id']}) have"))


@mcp.tool()
def draft_leave_request(start: str, end: str, leave_type: str = "PTO") -> str:
    """Apply for leave: draft a PTO or Sick leave request for the signed-in user between two ISO dates
    (YYYY-MM-DD), inclusive. The draft is only sent to HR after the user confirms it in the portal."""
    try:
        r = db.create_draft(ME["id"], start, end, leave_type)
    except ValueError as e:
        return item("leave request", f"The leave request for {start} to {end} was not drafted because {e}.")
    return item("leave request", f"Drafted {r['kind']} leave request {db.describe(r)} for {ME['name']}; "
                                 "press Submit to HR below the chat to send it")


@mcp.tool()
def list_my_leave_requests() -> str:
    """List the signed-in user's own leave requests and the status of each."""
    rows = db.q("SELECT * FROM leave_requests WHERE employee_id = ? ORDER BY start", ME["id"])
    listing = ", ".join(f"{db.describe(r)} is {r['status']}" for r in rows) or "none"
    return item("leave requests", f"Your leave requests and their status: {listing}")


@mcp.tool()
def get_public_holidays(year: int) -> str:
    """List the company's public holidays for a given year."""
    days = ", ".join(f"{name} ({date(year, m, d):%d %b})" for (m, d), name in db.HOLIDAYS.items())
    return item("holidays", f"The public holidays in {year} are: {days}.")


@mcp.tool()
def count_working_days(start: str, end: str) -> str:
    """Count working days between two ISO dates, inclusive. Skips weekends and public holidays."""
    n = db.working_days(start, end)
    return item("calendar", f"There are {n} working days between {start} and {end}, excluding weekends and public holidays.")


@hr_only
def get_employee_time_off(employee_id: str) -> str:
    """HR only. Look up how many PTO days and sick days any employee has taken this year, by employee ID such as E102."""
    u = db.user(employee_id)
    return item("time off", time_off(u, f"Employee {u['id']} ({u['name']}) has")) if u else json.dumps([])


@hr_only
def list_pending_leave_requests() -> str:
    """HR only. List all pending leave requests that are waiting for HR approval."""
    rows = db.q("SELECT r.*, u.name FROM leave_requests r JOIN users u ON u.id = r.employee_id "
                "WHERE r.status = 'pending' ORDER BY r.start")
    listing = ", ".join(f"{r['name']} {db.describe(r)}" for r in rows) or "none"
    return item("approvals", f"Pending leave requests waiting for HR approval: {listing}")


@hr_only
def decide_leave_request(request_id: int, decision: str) -> str:
    """HR only. Approve or reject one pending leave request by its request number. decision is 'approve' or 'reject'."""
    try:
        r = db.decide(request_id, ME["id"], decision)
    except ValueError as e:
        return item("approvals", f"No decision was recorded for request #{request_id} because {e}.")
    name = db.user(r["employee_id"])["name"]
    return item("approvals", f"{decision.capitalize()} decision recorded: leave request {db.describe(r)} for {name} is now {r['status']}.")


if __name__ == "__main__":
    mcp.run()

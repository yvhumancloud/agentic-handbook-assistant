"""MCP server exposing the assistant's tools over stdio.  Started by ai/graph.py as: python -m ai.mcp_server

The agent never imports these functions: it connects as an MCP client and
discovers them at runtime from their names, descriptions and schemas.
Every tool returns a JSON list of evidence items: {source, text, score?}.

Identity comes from the HR_USER environment variable set by the backend after
login, never from tool arguments, so the model cannot act as someone else.
Every HR action goes through backend/hr.py, the same access rules the web API
uses. Tools for managing other people are not even registered for employees.
"""
import json
import os
import sys
from datetime import date

from mcp.server.fastmcp import FastMCP

from backend import hr

from .ingest import get_store, ingest

ME = hr.user(os.getenv("HR_USER", ""))
if not ME:
    sys.exit("HR_USER must be set to a known user id")

mcp = FastMCP("handbook-hr", log_level="WARNING")
store = get_store()
if not store.get(limit=1)["ids"]:
    ingest()


def item(source: str, text: str) -> str:
    return json.dumps([{"source": f"HR portal › {source}", "text": text}])


def staff_only(fn):
    return mcp.tool()(fn) if ME["role"] != "employee" else fn


def time_off(u: dict, subject: str) -> str:
    return (f"{subject} taken {hr.taken(u['id'], 'PTO')} PTO days and {hr.taken(u['id'], 'Sick')} sick days "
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
    (YYYY-MM-DD), inclusive. The draft is only sent for approval after the user confirms it in the portal."""
    try:
        r = hr.create_request(ME, start, end, leave_type, status="draft")
    except ValueError as e:
        return item("leave request", f"The leave request for {start} to {end} was not drafted because {e}.")
    return item("leave request", f"Drafted {r['kind']} leave request {hr.describe(r)} for {ME['name']}; "
                                 "press Submit for approval below the chat to send it")


@mcp.tool()
def list_my_leave_requests() -> str:
    """List the signed-in user's own leave requests and the status of each."""
    listing = ", ".join(f"{hr.describe(r)} is {r['status']}" for r in hr.my_requests(ME)) or "none"
    return item("leave requests", f"Your leave requests and their status: {listing}")


@mcp.tool()
def get_public_holidays(year: int) -> str:
    """List the company's public holidays for a given year."""
    days = ", ".join(f"{h['name']} ({date.fromisoformat(h['date']):%d %b})" for h in hr.holidays(year))
    return item("holidays", f"The public holidays in {year} are: {days}.")


@mcp.tool()
def count_working_days(start: str, end: str) -> str:
    """Count working days between two ISO dates, inclusive. Skips weekends and public holidays."""
    n = hr.working_days(start, end)
    return item("calendar", f"There are {n} working days between {start} and {end}, excluding weekends and public holidays.")


@staff_only
def get_employee_time_off(employee_id: str) -> str:
    """Managers and HR. Look up how many PTO days and sick days an employee has taken this year, by employee ID
    such as E102. Managers can only look up their own direct reports."""
    try:
        u = hr.time_off(ME, employee_id)
    except PermissionError as e:
        return item("time off", f"No records were returned because {e}.")
    return item("time off", time_off(u, f"Employee {u['id']} ({u['name']}) has"))


@staff_only
def list_pending_leave_requests() -> str:
    """Managers and HR. List the pending leave requests that are waiting for the signed-in user's approval."""
    listing = ", ".join(f"{r['name']} {hr.describe(r)}" for r in hr.pending_for(ME)) or "none"
    return item("approvals", f"Pending leave requests waiting for your approval: {listing}")


@staff_only
def decide_leave_request(request_id: int, decision: str) -> str:
    """Managers and HR. Approve or reject one pending leave request by its request number.
    decision is 'approve' or 'reject'."""
    try:
        r = hr.decide(ME, request_id, decision)
    except (ValueError, PermissionError) as e:
        return item("approvals", f"No decision was recorded for request #{request_id} because {e}.")
    name = hr.user(r["employee_id"])["name"]
    return item("approvals", f"{decision.capitalize()} decision recorded: leave request {hr.describe(r)} for {name} is now {r['status']}.")


if __name__ == "__main__":
    mcp.run()

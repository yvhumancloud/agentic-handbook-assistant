"""MCP server exposing the assistant's tools over stdio.

The agent never imports these functions: it connects as an MCP client and
discovers them at runtime from their names, descriptions and schemas.
Every tool returns a JSON list of evidence items: {source, text, score?}.
"""
import json
from datetime import date, timedelta

from mcp.server.fastmcp import FastMCP

from ingest import get_store, ingest

mcp = FastMCP("handbook-hr", log_level="WARNING")
store = get_store()
if not store.get(limit=1)["ids"]:
    ingest()

# Mock HR system. Replace with a real HRIS API client.
EMPLOYEES = {
    "E101": ("Rohan Mehta", 18, 1),
    "E102": ("Asha Rao", 12, 3),
    "E103": ("Vikram Nair", 27, 0),
}
HOLIDAYS = {(1, 1): "New Year's Day", (1, 26): "Republic Day", (8, 15): "Independence Day",
            (10, 2): "Gandhi Jayanti", (12, 25): "Christmas Day"}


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
def get_time_off_taken(employee_id: str) -> str:
    """Look up how many PTO days and sick days an employee has taken this year, by employee ID such as E102."""
    if employee_id not in EMPLOYEES:
        return json.dumps([])
    name, pto, sick = EMPLOYEES[employee_id]
    text = f"Employee {employee_id} ({name}) has taken {pto} PTO days and {sick} sick days this year."
    return json.dumps([{"source": "HR API › time off", "text": text}])


@mcp.tool()
def get_public_holidays(year: int) -> str:
    """List the company's public holidays for a given year."""
    days = ", ".join(f"{name} ({date(year, m, d):%d %b})" for (m, d), name in HOLIDAYS.items())
    return json.dumps([{"source": "HR API › holidays", "text": f"The public holidays in {year} are: {days}."}])


@mcp.tool()
def count_working_days(start: str, end: str) -> str:
    """Count working days between two ISO dates, inclusive. Skips weekends and public holidays."""
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    n = sum(
        1 for i in range((b - a).days + 1)
        if (d := a + timedelta(days=i)).weekday() < 5 and (d.month, d.day) not in HOLIDAYS
    )
    text = f"There are {n} working days between {start} and {end}, excluding weekends and public holidays."
    return json.dumps([{"source": "HR API › calendar", "text": text}])


if __name__ == "__main__":
    mcp.run()

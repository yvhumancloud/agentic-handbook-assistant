"""HR portal API.  uv run uvicorn backend.main:app

Routes are thin: authentication here, every rule in hr.py.
Also serves the built frontend from web/dist when it exists.
"""
import re
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ai.graph import ask

from . import auth, hr
from .db import q

app = FastAPI(title="HR Portal API")
User = Depends(auth.current_user)
_history: dict[str, list[tuple[str, str]]] = {}  # ponytail: chat context per user in memory, lost on restart


@app.exception_handler(ValueError)
def bad_input(_, e: ValueError):
    return JSONResponse({"detail": str(e)[:1].upper() + str(e)[1:] + "."}, status_code=400)


@app.exception_handler(PermissionError)
def forbidden(_, e: PermissionError):
    return JSONResponse({"detail": str(e)[:1].upper() + str(e)[1:] + "."}, status_code=403)


# --- session ----------------------------------------------------------------

class Login(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


@app.post("/api/login")
def login(body: Login, response: Response):
    token = auth.login(body.email, body.password)
    # ponytail: add secure=True when served over HTTPS
    response.set_cookie(auth.COOKIE, token, httponly=True, samesite="lax", max_age=auth.SESSION_HOURS * 3600)
    return {"ok": True}


@app.post("/api/logout")
def logout(request: Request, response: Response):
    auth.logout(request.cookies.get(auth.COOKIE))
    response.delete_cookie(auth.COOKIE)
    return {"ok": True}


@app.get("/api/me")
def me(viewer: dict = User):
    return viewer


@app.get("/api/dashboard")
def dashboard(viewer: dict = User):
    return hr.dashboard(viewer)


# --- people -----------------------------------------------------------------

class NewUser(BaseModel):
    name: str = Field(max_length=80)
    role: str
    team: str = Field(max_length=40)
    manager_id: str | None = None


class UserUpdate(BaseModel):
    role: str
    team: str = Field(max_length=40)
    manager_id: str | None = None
    active: bool = True


@app.get("/api/people")
def people(viewer: dict = User):
    return hr.people(viewer)


@app.post("/api/people")
def create_user(body: NewUser, viewer: dict = User):
    return hr.create_user(viewer, body.name, body.role, body.team, body.manager_id)


@app.put("/api/people/{user_id}")
def update_user(user_id: str, body: UserUpdate, viewer: dict = User):
    return hr.update_user(viewer, user_id, body.role, body.team, body.manager_id, body.active)


# --- leave ------------------------------------------------------------------

class NewLeave(BaseModel):
    start: str
    end: str
    kind: str = "PTO"
    reason: str = Field("", max_length=200)


class Decision(BaseModel):
    decision: str


@app.get("/api/leave")
def leave(viewer: dict = User):
    return {"mine": hr.my_requests(viewer), "others": hr.others_requests(viewer)}


@app.post("/api/leave")
def apply(body: NewLeave, viewer: dict = User):
    return hr.create_request(viewer, body.start, body.end, body.kind, body.reason)


@app.post("/api/leave/{request_id}/submit")
def submit(request_id: int, viewer: dict = User):
    return hr.submit(viewer, request_id)


@app.post("/api/leave/{request_id}/cancel")
def cancel(request_id: int, viewer: dict = User):
    return hr.cancel(viewer, request_id)


@app.post("/api/leave/{request_id}/decide")
def decide(request_id: int, body: Decision, viewer: dict = User):
    return hr.decide(viewer, request_id, body.decision)


@app.get("/api/holidays/{year}")
def holidays(year: int, viewer: dict = User):
    if not 2000 <= year <= 2100:
        raise HTTPException(400, "Year out of range.")
    return hr.holidays(year)


# --- assistant ----------------------------------------------------------------

class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


class Feedback(BaseModel):
    question: str = Field(max_length=1000)
    answer: str = Field(max_length=4000)
    rating: str


@app.post("/api/chat")
async def chat(body: Question, viewer: dict = User):
    history = _history.setdefault(viewer["id"], [])
    result = await ask(body.question, viewer["id"], history[-6:])
    history += [("human", result["question"]), ("ai", result["answer"])]
    evidence = result.get("evidence", []) if result.get("verdict") == "PASS" else []
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", result["answer"])}
    return {
        "question": result["question"],  # redacted by the input guard; the raw text is not kept
        "answer": result["answer"],
        "trace": result["trace"],
        "sources": [{"n": n, "source": e["source"]} for n, e in enumerate(evidence, 1) if n in cited],
    }


@app.post("/api/feedback")
def feedback(body: Feedback, viewer: dict = User):
    if body.rating not in ("up", "down"):
        raise HTTPException(400, "Rating must be 'up' or 'down'.")
    q("INSERT INTO feedback (user_id, question, answer, rating) VALUES (?, ?, ?, ?)",
      viewer["id"], body.question, body.answer, body.rating)
    return {"ok": True}


# Must come last: everything that is not /api is the frontend.
DIST = Path(__file__).parent.parent / "web" / "dist"
if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")

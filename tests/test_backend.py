"""API self-check: login, role-based visibility and leave rules.  uv run python -m tests.test_backend"""
import os
import tempfile

os.environ["HR_DB"] = os.path.join(tempfile.mkdtemp(), "hr.db")  # tests never touch the real portal database

from fastapi.testclient import TestClient  # noqa: E402

from backend.main import app  # noqa: E402


def signed_in(name: str, password: str = "demo1234") -> TestClient:
    client = TestClient(app)
    response = client.post("/api/login", json={"email": f"{name}@example.com", "password": password})
    assert response.status_code == 200, response.text
    return client


def test_login():
    anonymous = TestClient(app)
    assert anonymous.get("/api/me").status_code == 401
    assert anonymous.get("/api/people").status_code == 401
    assert anonymous.post("/api/login", json={"email": "asha.rao@example.com", "password": "nope"}).status_code == 401
    assert anonymous.post("/api/login", json={"email": "nobody@example.com", "password": "demo1234"}).status_code == 401

    asha = signed_in("asha.rao")
    me = asha.get("/api/me").json()
    assert me["id"] == "E102" and "password_hash" not in me
    assert "httponly" in asha.post("/api/login", json={"email": "asha.rao@example.com", "password": "demo1234"}).headers["set-cookie"].lower()
    asha.post("/api/logout")
    assert asha.get("/api/me").status_code == 401


def test_lockout_after_repeated_failures():
    client = TestClient(app)
    attempt = lambda password: client.post("/api/login", json={"email": "tara.joshi@example.com", "password": password}).status_code  # noqa: E731
    assert [attempt("wrong") for _ in range(5)] == [401] * 5
    assert attempt("demo1234") == 429  # locked even with the right password


def test_who_sees_what():
    ids = lambda client: {p["id"] for p in client.get("/api/people").json()}  # noqa: E731
    owners = lambda client: {r["employee_id"] for r in client.get("/api/leave").json()["others"]}  # noqa: E731

    assert ids(signed_in("asha.rao")) == {"E102"}
    assert ids(signed_in("priya.menon")) == {"M201", "E101", "E102", "E107"}
    assert len(ids(signed_in("neha.kapoor"))) == len(ids(signed_in("dev.malhotra"))) == 14

    assert owners(signed_in("asha.rao")) == set()
    assert owners(signed_in("priya.menon")) == {"E101", "E102"}  # only direct reports
    assert {"E103", "E105", "M201", "M202"} <= owners(signed_in("neha.kapoor"))


def test_leave_flow_and_who_can_decide():
    asha, priya, sanjay, neha = (signed_in(n) for n in ("asha.rao", "priya.menon", "sanjay.gupta", "neha.kapoor"))

    bad = asha.post("/api/leave", json={"start": "2026-12-24", "end": "2026-12-21"})
    assert bad.status_code == 400 and "before the start" in bad.json()["detail"]
    assert asha.post("/api/leave", json={"start": "2026-03-04", "end": "2026-03-09"}).status_code == 400  # overlaps approved leave

    request = asha.post("/api/leave", json={"start": "2026-12-21", "end": "2026-12-24", "reason": "Family"}).json()
    assert request["status"] == "pending"
    decide = lambda client, number, decision="approve": client.post(f"/api/leave/{number}/decide", json={"decision": decision})  # noqa: E731

    assert decide(asha, request["id"]).status_code == 403  # own request
    assert decide(sanjay, request["id"]).status_code == 400  # another team's manager cannot even see it
    assert decide(priya, request["id"]).json()["status"] == "approved"  # her manager
    assert decide(priya, request["id"]).status_code == 400  # already decided

    assert decide(sanjay, 14).status_code == 403  # a manager's own request (#14 is Sanjay's)
    assert decide(neha, 14, "reject").json()["status"] == "rejected"  # HR decides it

    second = asha.post("/api/leave", json={"start": "2027-01-11", "end": "2027-01-12"}).json()
    assert asha.post(f"/api/leave/{second['id']}/cancel").json()["status"] == "cancelled"
    assert priya.post(f"/api/leave/{second['id']}/cancel").status_code == 400  # not hers to cancel


def test_only_admin_manages_users():
    neha, dev = signed_in("neha.kapoor"), signed_in("dev.malhotra")
    new = {"name": "Zoya Ali", "role": "employee", "team": "Sales", "manager_id": "M202"}
    assert neha.post("/api/people", json=new).status_code == 403
    created = dev.post("/api/people", json=new).json()
    assert created["id"] == "E109" and created["email"] == "zoya.ali@example.com"
    assert dev.post("/api/people", json={**new, "manager_id": "E101"}).status_code == 400  # manager must be a manager

    zoya = signed_in("zoya.ali")
    update = {"role": "employee", "team": "Sales", "manager_id": "M202", "active": False}
    assert neha.put("/api/people/E109", json=update).status_code == 403
    assert dev.put("/api/people/E109", json=update).json()["active"] == 0
    assert zoya.get("/api/me").status_code == 401  # deactivating ends the session
    assert TestClient(app).post("/api/login", json={"email": "zoya.ali@example.com", "password": "demo1234"}).status_code == 401
    assert dev.put("/api/people/A001", json={"role": "employee", "team": "IT", "manager_id": None, "active": True}).status_code == 400


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)

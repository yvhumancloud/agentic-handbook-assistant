"""HR portal.  uv run streamlit run app.py"""
import asyncio
import json
import re
from datetime import datetime

import streamlit as st

import db
from graph import ask, discover_tools
from ingest import ROOT
from llm import embedding_name, llm_name

FEEDBACK = ROOT / "feedback.jsonl"

st.set_page_config(page_title="HR Portal", page_icon="📘", layout="wide")
users = {u["id"]: u for u in db.q("SELECT * FROM users ORDER BY role, id")}


@st.cache_data
def tools(user_id: str):
    return asyncio.run(discover_tools(user_id))


with st.sidebar:
    st.subheader("Signed in as")
    me = users[st.selectbox("User", users, label_visibility="collapsed",
                            format_func=lambda i: f"{users[i]['name']} · {i} · {'HR' if users[i]['role'] == 'hr' else users[i]['team']}")]
    st.caption("Demo sign-in: pick any seeded user. There are no passwords.")
    view = st.radio("View", ["Chat", "My leave"] + (["Approvals", "Employees"] if me["role"] == "hr" else []),
                    label_visibility="collapsed")
    st.subheader("Models")
    st.markdown(f"LLM: `{llm_name()}`  \nEmbeddings: `{embedding_name()}`")
    ratings = [json.loads(line)["rating"] for line in FEEDBACK.read_text().splitlines()] if FEEDBACK.exists() else []
    st.markdown(f"Feedback: 👍 {ratings.count('up')}  ·  👎 {ratings.count('down')}")
    st.subheader(f"Tools {me['name'].split()[0]} can use (MCP)")
    st.markdown("  \n".join(f"`{name}`" for name, _ in tools(me["id"])))


def chat_view():
    st.title("📘 HR Assistant")
    st.caption("Ask about policy (from GitLab's public handbook), check your time off, or apply for leave.")
    chat = st.session_state.setdefault(f"chat-{me['id']}", [])

    for i, m in enumerate(chat):
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            if m["role"] == "user":
                continue
            cited = {int(n) for n in re.findall(r"\[(\d+)\]", m["content"])}
            for n, e in enumerate(m["evidence"], 1):
                if n in cited:
                    st.caption(f"[{n}] {e['source']}")
            with st.expander("Agent trace", expanded=i == len(chat) - 1):
                st.markdown("\n".join(f"{n}. {step}" for n, step in enumerate(m["trace"], 1)))
            if m["retrieved"]:
                with st.expander("Everything the tools returned"):
                    st.dataframe(m["retrieved"], column_order=["score", "source", "text"], hide_index=True)
            rating = st.feedback("thumbs", key=f"rating-{me['id']}-{i}")
            if rating is not None and "rating" not in m:
                m["rating"] = "up" if rating else "down"
                with FEEDBACK.open("a") as f:
                    f.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"), "question": m["question"],
                                        "answer": m["content"], "rating": m["rating"]}) + "\n")
                st.rerun()

    # Human in the loop: the agent can only draft a request. Sending it to HR takes a click.
    for r in db.q("SELECT * FROM leave_requests WHERE employee_id = ? AND status = 'draft'", me["id"]):
        with st.container(border=True):
            st.markdown(f"**Draft leave request** {db.describe(r)}")
            submit, discard, _ = st.columns([1, 1, 5])
            if submit.button("Submit to HR", key=f"submit{r['id']}", type="primary"):
                db.submit(r["id"], me["id"])
                st.toast(f"Request #{r['id']} sent to HR")
                st.rerun()
            if discard.button("Discard", key=f"discard{r['id']}"):
                db.discard(r["id"], me["id"])
                st.rerun()

    if question := st.chat_input("Ask a policy question, or say: apply for PTO from 2026-12-21 to 2026-12-24"):
        history = [("human" if m["role"] == "user" else "ai", m["content"]) for m in chat[-6:]]
        with st.spinner("Agents working…"):
            result = asyncio.run(ask(question, me["id"], history))
        shown = result["question"]  # the redacted question, never the raw one
        chat.append({"role": "user", "content": shown})
        chat.append({"role": "assistant", "content": result["answer"], "question": shown, "trace": result["trace"],
                     "evidence": result.get("evidence", []) if result.get("verdict") == "PASS" else [],
                     "retrieved": result.get("retrieved", [])})
        st.rerun()


def my_leave_view():
    st.title("My leave")
    pto, sick = st.columns(2)
    pto.metric("PTO days taken this year", db.taken(me["id"], "PTO"))
    sick.metric("Sick days taken this year", db.taken(me["id"], "Sick"))
    rows = db.q("SELECT * FROM leave_requests WHERE employee_id = ? ORDER BY start DESC", me["id"])
    st.dataframe([{"request": f"#{r['id']}", "type": r["kind"], "from": r["start"], "to": r["end"],
                   "working days": db.working_days(r["start"], r["end"]), "status": r["status"]} for r in rows],
                 hide_index=True)


def approvals_view():
    st.title("Leave approvals")
    rows = db.q("SELECT r.*, u.name, u.team FROM leave_requests r JOIN users u ON u.id = r.employee_id "
                "WHERE r.status = 'pending' ORDER BY r.start")
    if not rows:
        st.info("No requests are waiting for approval.")
    for r in rows:
        with st.container(border=True):
            info, approve, reject = st.columns([5, 1, 1])
            info.markdown(f"**{r['name']}** ({r['employee_id']}, {r['team']})  \n{db.describe(r)}")
            for column, decision in ((approve, "approve"), (reject, "reject")):
                if column.button(decision.capitalize(), key=f"{decision}{r['id']}", type="primary" if decision == "approve" else "secondary"):
                    db.decide(r["id"], me["id"], decision)
                    st.rerun()


def employees_view():
    st.title("Employees")
    st.dataframe([{"id": u["id"], "name": u["name"], "team": u["team"], "role": u["role"],
                   "PTO taken": db.taken(u["id"], "PTO"), "sick taken": db.taken(u["id"], "Sick")} for u in users.values()],
                 hide_index=True)


{"Chat": chat_view, "My leave": my_leave_view, "Approvals": approvals_view, "Employees": employees_view}[view]()

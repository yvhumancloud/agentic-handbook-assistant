"""Chat UI.  uv run streamlit run app.py"""
import asyncio
import json
import re
from datetime import datetime

import streamlit as st

from graph import ask, discover_tools
from ingest import ROOT
from llm import embedding_name, llm_name

FEEDBACK = ROOT / "feedback.jsonl"

st.set_page_config(page_title="Handbook Assistant", page_icon="📘", layout="wide")
chat = st.session_state.setdefault("chat", [])


@st.cache_data
def tools():
    return asyncio.run(discover_tools())


with st.sidebar:
    st.subheader("Models")
    st.markdown(f"LLM: `{llm_name()}`  \nEmbeddings: `{embedding_name()}`")
    st.subheader("User feedback")
    ratings = [json.loads(line)["rating"] for line in FEEDBACK.read_text().splitlines()] if FEEDBACK.exists() else []
    st.markdown(f"👍 {ratings.count('up')}  ·  👎 {ratings.count('down')}")
    st.subheader("Tools discovered over MCP")
    for name, description in tools():
        st.markdown(f"**`{name}`**  \n{description.splitlines()[0]}")

st.title("📘 Handbook Assistant")
st.caption("Multi-agent RAG over pages from GitLab's public handbook: researcher → writer → critic, with guardrails and a retry loop.")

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
        rating = st.feedback("thumbs", key=f"rating{i}")
        if rating is not None and "rating" not in m:
            m["rating"] = "up" if rating else "down"
            with FEEDBACK.open("a") as f:
                f.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"), "question": m["question"],
                                    "answer": m["content"], "rating": m["rating"]}) + "\n")
            st.rerun()

if question := st.chat_input("Ask about time off, expenses, passwords, onboarding or remote work"):
    with st.spinner("Agents working…"):
        result = asyncio.run(ask(question))
    # Store the redacted question, never the raw one.
    shown = result["question"]
    chat.append({"role": "user", "content": shown})
    chat.append({"role": "assistant", "content": result["answer"], "question": shown, "trace": result["trace"],
                 "evidence": result.get("evidence", []) if result.get("verdict") == "PASS" else [],
                 "retrieved": result.get("retrieved", [])})
    st.rerun()

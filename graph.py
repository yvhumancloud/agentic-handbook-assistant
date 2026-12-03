"""Multi-agent pipeline as a LangGraph state machine.

    input_guard -> researcher -> writer -> critic -> finish
                       ^   |                  |
                       |   +-> rewriter <-----+     (feedback loop, bounded by max_attempts)

researcher: tool-calling agent over tools discovered from the MCP server
writer:     answers only from the evidence, with citations
critic:     checks the answer is grounded in the evidence
rewriter:   rewrites the search query when retrieval or grounding fails
"""
import json
import os
import sys
from operator import add
from typing import Annotated, TypedDict

from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools
from langgraph.graph import END, START, StateGraph

from guardrails import injection_reason, redact
from ingest import ROOT
from llm import get_llm

MIN_SCORE = float(os.getenv("MIN_SCORE", "0.25"))  # retrieval hits below this similarity are discarded
REFUSAL = "I can't help with that request."
NOT_FOUND = "I couldn't find this in the handbook or HR systems, so I won't guess. Please check with HR."

RESEARCHER = (
    "[role:researcher] You gather evidence for an HR question. Call every tool that could help, "
    "using only the tools provided. Do not answer the question yourself."
)
WRITER = (
    "[role:writer] Answer the QUESTION using only the EVIDENCE. Be brief. Cite each claim with its "
    "evidence number like [1]. If the evidence does not answer the question, reply with an empty message."
)
CRITIC = (
    "[role:critic] Check whether every claim in the ANSWER is supported by the EVIDENCE. "
    "Reply 'PASS' or 'FAIL: <reason>' and nothing else."
)
REWRITER = (
    "[role:rewriter] Rewrite the question as a search query for a company handbook. Expand abbreviations "
    "and slang into formal policy terms. Reply with the query only."
)


class State(TypedDict, total=False):
    question: str
    query: str
    evidence: list[dict]
    retrieved: list[dict]
    answer: str
    verdict: str
    attempts: int
    trace: Annotated[list[str], add]


def _items(message) -> list[dict]:
    content = message.content
    if not isinstance(content, str):
        content = "".join(b.get("text", "") for b in content if isinstance(b, dict))
    try:
        return json.loads(content)
    except ValueError:
        return []  # tool error text, not evidence


def _numbered(evidence: list[dict]) -> str:
    return "\n".join(f"[{i}] ({e['source']}) {e['text']}" for i, e in enumerate(evidence, 1))


def build_graph(tools, max_attempts: int = 2):
    llm = get_llm()
    researcher = create_agent(llm, tools, system_prompt=RESEARCHER)

    def input_guard(s: State):
        if reason := injection_reason(s["question"]):
            return {"answer": REFUSAL, "verdict": "BLOCKED", "trace": [f"**input guard** blocked: {reason}"]}
        clean, found = redact(s["question"])
        note = f"redacted {', '.join(found)} before any model saw it" if found else "passed"
        return {"question": clean, "query": clean, "attempts": 0, "trace": [f"**input guard** {note}"]}

    async def research(s: State):
        out = await researcher.ainvoke({"messages": [("human", s["query"])]})
        calls = [f"`{c['name']}({json.dumps(c['args'])})`" for m in out["messages"] if m.type == "ai" for c in m.tool_calls]
        retrieved = [e for m in out["messages"] if m.type == "tool" for e in _items(m)]
        evidence = [e for e in retrieved if e.get("score", 1.0) >= MIN_SCORE]
        return {
            "evidence": evidence, "retrieved": retrieved, "verdict": "", "attempts": s["attempts"] + 1,
            "trace": [f"**researcher** (attempt {s['attempts'] + 1}) called {', '.join(calls) or 'no tools'} "
                      f"and kept {len(evidence)} of {len(retrieved)} results (similarity ≥ {MIN_SCORE})"],
        }

    async def rewrite(s: State):
        msg = await llm.ainvoke([("system", REWRITER), ("human", s["question"])])
        return {"query": msg.content, "trace": [f"**rewriter** retrying with query: “{msg.content}”"]}

    async def write(s: State):
        prompt = f"QUESTION: {s['question']}\nSEARCH QUERY: {s['query']}\nEVIDENCE:\n{_numbered(s['evidence'])}"
        msg = await llm.ainvoke([("system", WRITER), ("human", prompt)])
        return {"answer": msg.content, "trace": ["**writer** drafted an answer from the evidence"]}

    async def critique(s: State):
        prompt = f"QUESTION: {s['question']}\nANSWER: {s['answer']}\nEVIDENCE:\n{_numbered(s['evidence'])}"
        msg = await llm.ainvoke([("system", CRITIC), ("human", prompt)])
        verdict = "PASS" if msg.content.strip().upper().startswith("PASS") else msg.content.strip()
        return {"verdict": verdict, "trace": [f"**critic** grounding check: {verdict}"]}

    def finish(s: State):
        if s.get("verdict") == "BLOCKED":
            return {}
        if s.get("verdict") != "PASS":
            return {"answer": NOT_FOUND, "trace": ["**output guard** no grounded answer, refusing to guess"]}
        clean, found = redact(s["answer"])
        return {"answer": clean, "trace": ["**output guard** " + (f"redacted {found}" if found else "passed")]}

    def retry_or_finish(s: State):
        return "rewrite" if s["attempts"] < max_attempts else "finish"

    g = StateGraph(State)
    for name, node in [("input_guard", input_guard), ("research", research), ("rewrite", rewrite),
                       ("write", write), ("critique", critique), ("finish", finish)]:
        g.add_node(name, node)
    g.add_edge(START, "input_guard")
    g.add_conditional_edges("input_guard", lambda s: "finish" if s.get("verdict") == "BLOCKED" else "research")
    g.add_conditional_edges("research", lambda s: "write" if s["evidence"] else retry_or_finish(s))
    g.add_edge("rewrite", "research")
    g.add_edge("write", "critique")
    g.add_conditional_edges("critique", lambda s: "finish" if s["verdict"] == "PASS" else retry_or_finish(s))
    g.add_edge("finish", END)
    return g.compile()


def _client() -> MultiServerMCPClient:
    return MultiServerMCPClient(
        {"hr": {"command": sys.executable, "args": [str(ROOT / "mcp_server.py")], "transport": "stdio"}}
    )


async def discover_tools() -> list[tuple[str, str]]:
    return [(t.name, t.description) for t in await _client().get_tools()]


async def ask(question: str, max_attempts: int = 2) -> State:
    async with _client().session("hr") as session:
        tools = await load_mcp_tools(session)  # tool discovery: nothing about the tools is hard-coded here
        return await build_graph(tools, max_attempts).ainvoke({"question": question})

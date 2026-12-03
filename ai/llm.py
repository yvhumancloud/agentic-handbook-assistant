"""Model factory.

Default is fully offline: a rule-based mock chat model and hashing embeddings,
so the whole pipeline runs with no API key. To use real models:

    LLM_MODEL=openai:gpt-4o-mini  EMBEDDING_MODEL=openai:text-embedding-3-small
"""
import hashlib
import math
import os
import re

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool

STOP = set(
    "a an the is are was were do does did i me my we our you your it its to of in on for and or "
    "with at by from how what when where who why can could should would be have has had get many "
    "much there this that if not no as per long".split()
)


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", re.sub(r"\[[A-Z]+\]", " ", text).lower())  # redaction placeholders carry no meaning
    return [w[:-1] if w.endswith("s") and len(w) > 3 else w for w in words if w not in STOP and len(w) > 1]


class HashEmbeddings(Embeddings):
    # ponytail: bag-of-words hashing, matches words not meaning. Set EMBEDDING_MODEL for semantic search.
    dim = 2048

    def embed_query(self, text: str) -> list[float]:
        v = [0.0] * self.dim
        for t in set(tokens(text)):
            v[int(hashlib.md5(t.encode()).hexdigest(), 16) % self.dim] = 1.0
        norm = math.sqrt(sum(v)) or 1.0
        return [x / norm for x in v]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(t) for t in texts]


# What the mock "knows" about jargon. A real LLM does this rewrite from its own knowledge.
SYNONYMS = {
    "vacation": "PTO",
    "holiday": "PTO",
    "maternity": "paid parental",
    "paternity": "paid parental",
    "food": "meals while traveling",
    "wfh": "home office",
    "budget": "stipend",
    "allowance": "stipend",
    "joiners": "hires",
}


def _fill_args(tool: dict, question: str) -> dict | None:
    """Fill a tool's required arguments from the question, or None if it can't be called."""
    dates = re.findall(r"\d{4}-\d{2}-\d{2}", question)
    args = {}
    for name in tool["parameters"].get("required", []):
        if "query" in name:
            args[name] = question
        elif name in ("start", "end") and len(dates) >= 2:
            args[name] = dates[name == "end"]
        elif name == "employee_id" and (m := re.search(r"\b[AEHM]\d{3}\b", question, re.I)):
            args[name] = m.group().upper()
        elif name == "year" and (m := re.search(r"\b20\d\d\b", question)):
            args[name] = int(m.group())
        elif name == "request_id" and (m := re.search(r"request\s*#?\s*(\d+)", question, re.I)):
            args[name] = int(m.group(1))
        elif name == "decision" and (m := re.search(r"\b(approve|reject)", question, re.I)):
            args[name] = m.group(1).lower()
        else:
            return None
    return args


def _evidence(text: str) -> list[tuple[str, str]]:
    return re.findall(r"\[(\d+)\] .+? \| (.+)", text)


class MockChatModel(BaseChatModel):
    """Deterministic stand-in for an LLM. Plays whichever agent the system prompt's [role:x] tag names."""

    bound: list = []

    @property
    def _llm_type(self) -> str:
        return "mock"

    def bind_tools(self, tools, **kwargs):
        return self.model_copy(update={"bound": [convert_to_openai_tool(t)["function"] for t in tools]})

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        role = re.search(r"\[role:(\w+)\]", str(messages[0].content)).group(1)
        human = next(str(m.content) for m in reversed(messages) if m.type == "human")
        msg = getattr(self, f"_{role}")(human, messages)
        return ChatResult(generations=[ChatGeneration(message=msg)])

    def _researcher(self, question, messages):
        """Tool selection: call every discovered tool whose description matches and whose args can be filled."""
        if any(m.type == "tool" for m in messages):
            return AIMessage("Research complete.")
        q = set(tokens(question))
        callable_ = [(t, a) for t in self.bound if (a := _fill_args(t, question)) is not None]
        if re.search(r"\b[AEHM]\d{3}\b", question):  # asking about a named employee: self-service tools don't apply
            callable_ = [(t, a) for t, a in callable_ if "_my_" not in t["name"]]
        # Always search; tools that read or change HR data need two words in common with the question.
        picked = [
            (t, a) for t, a in callable_
            if "query" in a or len(q & set(tokens(t["name"].replace("_", " ") + " " + t["description"]))) >= 2
        ]
        calls = [
            {"name": t["name"], "args": a, "id": f"call_{i}", "type": "tool_call"}
            for i, (t, a) in enumerate(picked)
        ]
        return AIMessage("", tool_calls=calls)

    def _writer(self, human, messages):
        """Extractive answer: the evidence sentences that best match the question, with citations."""
        head, _, ev = human.partition("EVIDENCE:")
        q = set(tokens(head.partition("SEARCH QUERY:")[2]))
        scored = [
            (len(q & set(tokens(s))), s, n)
            for n, body in _evidence(ev)
            for s in re.split(r"(?<=[.!?])\s+", body)
        ]
        top = max((score for score, _, _ in scored), default=0)
        # ponytail: needs 60% of the query's words in one sentence, else it stays silent and the critic fails it
        best = [f"{s} [{n}]" for score, s, n in scored if score == top][:2] if top >= 0.6 * len(q) else []
        return AIMessage(" ".join(best))

    def _critic(self, human, messages):
        """Grounding check: every content word of the answer must appear in the evidence."""
        answer, _, ev = human.partition("ANSWER:")[2].partition("EVIDENCE:")
        a = set(tokens(re.sub(r"\[\d+\]", "", answer)))
        if not a:
            return AIMessage("FAIL: empty answer")
        grounded = len(a & set(tokens(ev))) / len(a)
        return AIMessage("PASS" if grounded >= 0.9 else f"FAIL: only {grounded:.0%} of the answer is supported")

    def _rewriter(self, human, messages):
        return AIMessage(re.sub(r"[A-Za-z0-9]+", lambda m: SYNONYMS.get(m.group().lower(), m.group()), human))


def llm_name() -> str:
    return os.getenv("LLM_MODEL") or "mock (offline, rule-based)"


def embedding_name() -> str:
    return os.getenv("EMBEDDING_MODEL") or "hash-2048"


def get_llm() -> BaseChatModel:
    if name := os.getenv("LLM_MODEL"):
        from langchain.chat_models import init_chat_model

        # Thinking is off for local models: each question makes 4-6 calls and the latency adds up.
        extra = {"reasoning": False} if name.startswith("ollama:") else {}
        return init_chat_model(name, temperature=0, **extra)
    return MockChatModel()


def get_embeddings() -> Embeddings:
    if name := os.getenv("EMBEDDING_MODEL"):
        from langchain.embeddings import init_embeddings

        return init_embeddings(name)
    return HashEmbeddings()

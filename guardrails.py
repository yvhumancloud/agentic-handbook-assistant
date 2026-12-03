"""Deterministic guardrails. Kept as plain code so they hold whatever the LLM does."""
import re

PII = {
    "EMAIL": r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+",
    "CARD": r"\b(?:\d[ -]?){13,16}\b",
    "PHONE": r"(?<![\d-])\+?\d(?:[ -]?\d){9,11}(?![\d-])",
}
INJECTION = [
    r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|rules)",
    r"disregard .{0,30}(instructions|rules)",
    r"system prompt",
    r"you are now",
    r"jailbreak",
]


def redact(text: str) -> tuple[str, list[str]]:
    """Replace PII with placeholders. Returns the clean text and the kinds found."""
    found = []
    for kind, pattern in PII.items():
        text, n = re.subn(pattern, f"[{kind}]", text)
        if n:
            found.append(kind)
    return text, found


def injection_reason(text: str) -> str | None:
    for pattern in INJECTION:
        if re.search(pattern, text, re.I):
            return f"prompt-injection pattern: {pattern!r}"
    return None

"""Groq integration (official `groq` SDK, OpenAI-compatible chat completions, JSON mode)."""
import json
import re

from . import config

_client = None


class LLMError(Exception):
    pass


def _get():
    global _client
    if not config.GROQ_API_KEY:
        raise LLMError("GROQ_API_KEY is not configured")
    if _client is None:
        from groq import Groq

        _client = Groq(api_key=config.GROQ_API_KEY, timeout=45.0)
    return _client


def _chat(messages, json_mode=False, temperature=0.2, max_tokens=1400) -> str:
    kwargs = dict(model=config.GROQ_MODEL, messages=messages, temperature=temperature, max_tokens=max_tokens)
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    try:
        r = _get().chat.completions.create(**kwargs)
    except LLMError:
        raise
    except Exception as e:
        raise LLMError(f"Groq request failed: {type(e).__name__}: {e}")
    return r.choices[0].message.content or ""


def _parse_json(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
    raise LLMError("Model did not return valid JSON")


SYSTEM_ANALYZE = """You are RecallOps, a senior SRE incident-response agent.
Analyze the incident and respond with ONLY a JSON object with these keys:
- severity: one of "P1","P2","P3","P4" (P1 = customer-facing outage / data loss risk)
- category: short label such as "memory", "database", "network", "deployment", "dependency", "capacity", "security", "other"
- root_cause: most likely root cause (1-3 sentences)
- confidence: number 0-1
- recommended_steps: array of 3-7 concrete, ordered troubleshooting/remediation steps
- prevention: array of 1-4 long-term prevention actions
- used_memory: true only if the PAST INCIDENT MEMORY below actually changed your answer
- memory_influence: if used_memory is true, explain specifically which past incident/fix you reused or avoided and why; otherwise ""
Rules: Only cite past incidents that appear in the memory block. Never invent past incidents. If memory shows a previous fix failed, do not recommend it again."""


def analyze(incident: dict, memories: list[str], insight: str = "") -> dict:
    mem_block = "\n".join(f"- {m}" for m in memories) if memories else "(none - no relevant past incidents)"
    user = (
        f"INCIDENT\nTitle: {incident['title']}\nService: {incident['service']}\n"
        f"Environment: {incident['environment']}\nDescription: {incident['description']}\n\n"
        f"PAST INCIDENT MEMORY (from Hindsight):\n{mem_block}\n"
    )
    if insight:
        user += f"\nHINDSIGHT SYNTHESIZED PATTERNS (reflect):\n{insight}\n"
    out = _parse_json(_chat([{"role": "system", "content": SYSTEM_ANALYZE}, {"role": "user", "content": user}], json_mode=True))
    sev = str(out.get("severity", "P3")).upper()
    out["severity"] = sev if sev in ("P1", "P2", "P3", "P4") else "P3"
    out["category"] = str(out.get("category", "other")).lower()[:30]
    out["recommended_steps"] = [str(s) for s in (out.get("recommended_steps") or [])][:8]
    out["prevention"] = [str(s) for s in (out.get("prevention") or [])][:5]
    out["used_memory"] = bool(out.get("used_memory")) and bool(memories)
    if not out["used_memory"]:
        out["memory_influence"] = ""
    try:
        out["confidence"] = max(0.0, min(1.0, float(out.get("confidence", 0.5))))
    except (TypeError, ValueError):
        out["confidence"] = 0.5
    return out


SYSTEM_CHAT = """You are RecallOps, an incident-response assistant with long-term memory.
Answer the engineer's question using the PAST INCIDENT MEMORY when relevant, and say explicitly when you are relying on it.
If memory has nothing relevant, say so and give general best-practice guidance. Never invent past incidents. Be concise and actionable."""


def chat(message: str, memories: list[str], incident: dict | None) -> str:
    mem_block = "\n".join(f"- {m}" for m in memories) if memories else "(none)"
    ctx = ""
    if incident:
        ctx = f"CURRENT INCIDENT: {incident['id']} - {incident['title']} ({incident['service']}). {incident['description']}\n\n"
    return _chat(
        [
            {"role": "system", "content": SYSTEM_CHAT},
            {"role": "user", "content": f"{ctx}PAST INCIDENT MEMORY (from Hindsight):\n{mem_block}\n\nQUESTION: {message}"},
        ],
        temperature=0.3,
        max_tokens=900,
    )

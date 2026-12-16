"""Thin wrapper around the official `hindsight-client` SDK.
Methods used (per Hindsight docs): create_bank, retain, recall, reflect."""
import time
from typing import Optional

from . import config, db

_client = None
_bank_ready = False


class MemoryUnavailable(Exception):
    pass


def get_client():
    global _client
    if not config.HINDSIGHT_API_KEY:
        raise MemoryUnavailable("HINDSIGHT_API_KEY is not configured")
    if _client is None:
        from hindsight_client import Hindsight

        _client = Hindsight(
            base_url=config.HINDSIGHT_BASE_URL,
            api_key=config.HINDSIGHT_API_KEY,
            timeout=60.0,
        )
    return _client


def ensure_bank():
    """Create the memory bank once (idempotent per Hindsight docs: create_bank upserts)."""
    global _bank_ready
    if _bank_ready:
        return
    c = get_client()
    try:
        c.create_bank(
            bank_id=config.HINDSIGHT_BANK_ID,
            name="RecallOps Incident Memory",
            background=(
                "Incident-response memory for software engineering and DevOps teams. "
                "Remember incident symptoms, root causes, troubleshooting steps, what fixed the "
                "problem, what failed, and recurring patterns per service."
            ),
        )
    except Exception as e:  # bank may already exist; real failures surface on retain/recall
        db.log_activity("bank", f"create_bank skipped/failed: {type(e).__name__}: {e}", ok=False)
    _bank_ready = True


def retain_incident(incident_id: str, content: str, tags: list[str]) -> dict:
    t0 = time.time()
    try:
        ensure_bank()
        c = get_client()
        try:
            c.retain(bank_id=config.HINDSIGHT_BANK_ID, content=content,
                     context="software incident postmortem", tags=tags)
        except TypeError:  # older SDK without tags/context kwargs
            c.retain(bank_id=config.HINDSIGHT_BANK_ID, content=content)
        ms = int((time.time() - t0) * 1000)
        db.log_activity("retain", f"Stored {incident_id} in Hindsight", 1, ms, True, [content[:240]])
        return {"ok": True, "latency_ms": ms}
    except Exception as e:
        ms = int((time.time() - t0) * 1000)
        db.log_activity("retain", f"{incident_id} FAILED: {type(e).__name__}: {e}", 0, ms, False)
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "latency_ms": ms}


def recall(query: str, label: str = "recall", max_tokens: int = 2048) -> dict:
    t0 = time.time()
    try:
        ensure_bank()
        res = get_client().recall(
            bank_id=config.HINDSIGHT_BANK_ID, query=query, max_tokens=max_tokens, budget="mid"
        )
        memories = [m.text for m in (res.results or []) if getattr(m, "text", None)]
        ms = int((time.time() - t0) * 1000)
        db.log_activity("recall", f"{label}: {query[:120]}", len(memories), ms, True, [m[:240] for m in memories[:5]])
        return {"ok": True, "memories": memories, "latency_ms": ms}
    except Exception as e:
        ms = int((time.time() - t0) * 1000)
        db.log_activity("recall", f"{label} FAILED: {type(e).__name__}: {e}", 0, ms, False)
        return {"ok": False, "memories": [], "error": f"{type(e).__name__}: {e}", "latency_ms": ms}


def reflect(query: str, context: Optional[str] = None) -> dict:
    t0 = time.time()
    try:
        ensure_bank()
        kwargs = {"bank_id": config.HINDSIGHT_BANK_ID, "query": query, "budget": "low"}
        if context:
            kwargs["context"] = context
        res = get_client().reflect(**kwargs)
        ms = int((time.time() - t0) * 1000)
        db.log_activity("reflect", query[:120], 1, ms, True, [(res.text or "")[:240]])
        return {"ok": True, "text": res.text or "", "latency_ms": ms}
    except Exception as e:
        ms = int((time.time() - t0) * 1000)
        db.log_activity("reflect", f"FAILED: {type(e).__name__}: {e}", 0, ms, False)
        return {"ok": False, "text": "", "error": f"{type(e).__name__}: {e}", "latency_ms": ms}

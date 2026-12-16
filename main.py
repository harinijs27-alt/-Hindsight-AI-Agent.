import time
from collections import defaultdict, deque

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import config, db, llm, memory
from .schemas import ChatIn, IncidentIn, ResolveIn, SearchIn

app = FastAPI(title="RecallOps AI API", version="1.0.0",
              description="Incident response agent with persistent memory (Hindsight) and Groq LLM.")
app.add_middleware(CORSMiddleware, allow_origins=config.ALLOWED_ORIGINS, allow_methods=["*"], allow_headers=["*"])

_hits: dict[str, deque] = defaultdict(deque)


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.method != "OPTIONS":
        ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "?")).split(",")[0].strip()
        q, t = _hits[ip], time.time()
        while q and t - q[0] > 60:
            q.popleft()
        if len(q) >= config.RATE_LIMIT_PER_MIN:
            return JSONResponse({"detail": "Rate limit exceeded. Try again in a minute."}, status_code=429)
        q.append(t)
    return await call_next(request)


def _query_for(inc) -> str:
    return f"{inc['title']}. {inc['description']} (service: {inc['service']})"


def _gather_memory(inc: dict, label: str) -> dict:
    rec = memory.recall(_query_for(inc), label=label)
    insight, refl = "", None
    if config.USE_REFLECT and rec["ok"] and len(rec["memories"]) >= 2:
        refl = memory.reflect(
            "What recurring patterns, root causes and proven or failed fixes apply to this incident?",
            context=_query_for(inc),
        )
        insight = refl["text"] if refl["ok"] else ""
    return {"recall": rec, "insight": insight, "reflect": refl}


def _analysis_payload(inc: dict, mem: dict, use_memory: bool = True) -> dict:
    memories = mem["recall"]["memories"] if use_memory else []
    a = llm.analyze(inc, memories, mem["insight"] if use_memory else "")
    a["memories_recalled"] = len(memories)
    a["recalled_snippets"] = memories[:6]
    a["reflect_insight"] = mem["insight"] if use_memory else ""
    a["memory_error"] = mem["recall"].get("error") if use_memory else None
    return a


def _retain_text(inc: dict, r: ResolveIn) -> str:
    sev = (inc.get("analysis") or {}).get("severity", inc["severity"])
    outcome = {"worked": "The fix WORKED and fully resolved the incident.",
               "partial": "The fix only PARTIALLY worked.",
               "failed": "The fix FAILED and should not be repeated blindly."}[r.outcome]
    mins = f" Time to resolve: {r.minutes_to_resolve} minutes." if r.minutes_to_resolve is not None else ""
    return (
        f"Incident {inc['id']} on service '{inc['service']}' ({inc['environment']}), severity {sev}, "
        f"category {inc['category']}. Title: {inc['title']}. Symptoms: {inc['description']} "
        f"Root cause: {r.root_cause} Resolution applied: {r.resolution} {outcome}{mins}"
    )


@app.get("/api/health")
def health():
    return {"status": "ok", "groq_configured": bool(config.GROQ_API_KEY),
            "hindsight_configured": bool(config.HINDSIGHT_API_KEY), "model": config.GROQ_MODEL,
            "bank_id": config.HINDSIGHT_BANK_ID}


@app.post("/api/incidents")
def create_incident(body: IncidentIn):
    inc = {"id": db.next_id(), **body.model_dump(), "severity": "P3", "category": "other"}
    mem = _gather_memory(inc, "analyze " + inc["id"])
    try:
        analysis = _analysis_payload(inc, mem)
    except llm.LLMError as e:
        raise HTTPException(502, str(e))
    inc.update(severity=analysis["severity"], category=analysis["category"], analysis=analysis)
    db.insert_incident(inc)
    return db.get_incident(inc["id"])


@app.get("/api/incidents")
def incidents():
    return db.list_incidents()


@app.get("/api/incidents/{iid}")
def incident(iid: str):
    inc = db.get_incident(iid)
    if not inc:
        raise HTTPException(404, "Incident not found")
    return inc


@app.post("/api/incidents/{iid}/resolve")
def resolve(iid: str, body: ResolveIn):
    inc = db.get_incident(iid)
    if not inc:
        raise HTTPException(404, "Incident not found")
    if inc["status"] == "resolved":
        raise HTTPException(409, "Incident already resolved")
    tags = ["incident", f"service:{inc['service'].lower()}", f"category:{inc['category']}", f"outcome:{body.outcome}"]
    result = memory.retain_incident(iid, _retain_text(inc, body), tags)
    db.resolve_incident(iid, {**body.model_dump(), "retained_in_hindsight": result["ok"],
                              "retain_error": result.get("error")})
    return {"incident": db.get_incident(iid), "memory": result}


@app.post("/api/chat")
def chat(body: ChatIn):
    inc = db.get_incident(body.incident_id) if body.incident_id else None
    q = body.message + (f" (service: {inc['service']})" if inc else "")
    rec = memory.recall(q, label="chat")
    try:
        answer = llm.chat(body.message, rec["memories"], inc)
    except llm.LLMError as e:
        raise HTTPException(502, str(e))
    return {"answer": answer, "memories_recalled": len(rec["memories"]), "snippets": rec["memories"][:5],
            "memory_error": rec.get("error")}


@app.post("/api/memory/search")
def memory_search(body: SearchIn):
    return memory.recall(body.query, label="manual search")


@app.get("/api/memory/insights")
def insights():
    return memory.reflect("Summarize the recurring incident patterns, most common root causes, and which fixes have worked or failed.")


@app.get("/api/memory/activity")
def activity():
    return db.list_activity()


@app.post("/api/demo/compare")
def compare(body: IncidentIn):
    """Runs the SAME incident through Groq twice: without memory, then with Hindsight memory. Nothing is stored."""
    inc = {"id": "DEMO", **body.model_dump(), "severity": "P3", "category": "other"}
    mem = _gather_memory(inc, "compare")
    try:
        without = _analysis_payload(inc, mem, use_memory=False)
        with_mem = _analysis_payload(inc, mem, use_memory=True)
    except llm.LLMError as e:
        raise HTTPException(502, str(e))
    return {"without_memory": without, "with_memory": with_mem}


@app.get("/api/analytics")
def analytics():
    items = db.list_incidents()
    sev, cat = defaultdict(int), defaultdict(int)
    resolved = reused = 0
    for i in items:
        sev[i["severity"]] += 1
        cat[i["category"]] += 1
        resolved += i["status"] == "resolved"
        reused += bool((i.get("analysis") or {}).get("used_memory"))
    mins = [i["resolution"]["minutes_to_resolve"] for i in items
            if i.get("resolution") and i["resolution"].get("minutes_to_resolve") is not None]
    acts = db.list_activity(500)
    return {"total": len(items), "open": len(items) - resolved, "resolved": resolved,
            "memory_assisted": reused, "by_severity": dict(sev), "by_category": dict(cat),
            "avg_minutes_to_resolve": round(sum(mins) / len(mins), 1) if mins else None,
            "memory_retains": sum(1 for a in acts if a["kind"] == "retain" and a["ok"]),
            "memory_recalls": sum(1 for a in acts if a["kind"] == "recall" and a["ok"])}

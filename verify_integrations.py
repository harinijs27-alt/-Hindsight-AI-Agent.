"""LIVE check of Hindsight + Groq with your real keys (run in Codespaces / Replit / Render shell).
    cd backend && python ../scripts/verify_integrations.py
Proves memory is genuinely persisted (retain) and retrieved (recall) and that Groq responds."""
import sys, time, uuid, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from app import config, llm, memory  # noqa: E402

ok = True
print("Bank:", config.HINDSIGHT_BANK_ID, "| Hindsight:", config.HINDSIGHT_BASE_URL, "| Model:", config.GROQ_MODEL)

marker = f"verify-{uuid.uuid4().hex[:8]}"
text = (f"Incident VERIFY-{marker} on service 'zebra-cache-{marker}'. Root cause: unbounded in-memory cache caused "
        f"OutOfMemory crash. Resolution applied: added LRU eviction and raised container memory limit. The fix WORKED.")
r = memory.retain_incident(f"VERIFY-{marker}", text, ["incident", "verification"])
print("RETAIN:", r)
ok &= r["ok"]

found = False
for i in range(12):  # Hindsight extracts facts asynchronously; poll up to ~60s
    rec = memory.recall(f"zebra-cache-{marker} out of memory crash fix")
    if rec["ok"] and any(marker in m or "LRU" in m for m in rec["memories"]):
        found = True
        print(f"RECALL: found persisted memory after ~{i*5}s ->", rec["memories"][0][:140])
        break
    time.sleep(5)
print("RECALL OK" if found else "RECALL FAILED (see error / check API key, base URL)", rec.get("error", ""))
ok &= found

try:
    out = llm.analyze({"title": "Pod OOMKilled", "service": "api", "environment": "production",
                       "description": "API pods restart every 20 minutes with exit code 137."}, [])
    print("GROQ OK ->", out["severity"], out["category"], "|", out["root_cause"][:100])
except Exception as e:
    ok = False
    print("GROQ FAILED:", e)

print("\nALL INTEGRATIONS VERIFIED" if ok else "\nSOME CHECKS FAILED")
sys.exit(0 if ok else 1)

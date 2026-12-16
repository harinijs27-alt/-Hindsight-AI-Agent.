"""Offline unit tests: SDKs are replaced by fakes, so no network or API keys are needed.
Run:  cd backend && python -m unittest discover -s tests -v"""
import json, os, sys, tempfile, types, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.update(GROQ_API_KEY="test", HINDSIGHT_API_KEY="test", DB_PATH=os.path.join(tempfile.mkdtemp(), "t.db"))

try:
    import dotenv  # noqa
except ImportError:
    m = types.ModuleType("dotenv"); m.load_dotenv = lambda *a, **k: None; sys.modules["dotenv"] = m

STORE = []


class FakeHindsight:
    def __init__(self, **kw): pass
    def create_bank(self, **kw): return types.SimpleNamespace(bank_id=kw["bank_id"])
    def retain(self, bank_id, content, **kw): STORE.append(content)
    def recall(self, bank_id, query, **kw):
        words = set(query.lower().split())
        hits = [c for c in STORE if words & set(c.lower().split())]
        return types.SimpleNamespace(results=[types.SimpleNamespace(text=h) for h in hits])
    def reflect(self, **kw): return types.SimpleNamespace(text="Pattern: memory leaks fixed by limits.")


class FakeGroq:
    last_user = ""
    def __init__(self, **kw):
        outer = self
        class C:
            def create(_, **k):
                FakeGroq.last_user = k["messages"][-1]["content"]
                body = {"severity": "p1", "category": "Memory", "root_cause": "leak", "confidence": 7,
                        "recommended_steps": ["restart", "set limit"], "prevention": ["alerts"],
                        "used_memory": True, "memory_influence": "reused fix"}
                return types.SimpleNamespace(choices=[types.SimpleNamespace(message=types.SimpleNamespace(content=json.dumps(body)))])
        self.chat = types.SimpleNamespace(completions=C())


sys.modules["hindsight_client"] = types.SimpleNamespace(Hindsight=FakeHindsight)
sys.modules["groq"] = types.SimpleNamespace(Groq=FakeGroq)

from app import db, llm, memory  # noqa: E402


class Core(unittest.TestCase):
    def test_retain_then_recall_roundtrip(self):
        r = memory.retain_incident("INC-1", "Service payment-api OOM root cause leak resolution raised memory limit", ["incident"])
        self.assertTrue(r["ok"])
        rec = memory.recall("payment-api OOM crash")
        self.assertTrue(rec["ok"]); self.assertEqual(len(rec["memories"]), 1)
        kinds = [a["kind"] for a in db.list_activity()]
        self.assertIn("retain", kinds); self.assertIn("recall", kinds)

    def test_llm_normalizes_output_and_uses_memory(self):
        inc = {"title": "t", "service": "s", "environment": "production", "description": "d"}
        out = llm.analyze(inc, ["past fix"], "insight")
        self.assertEqual(out["severity"], "P1"); self.assertEqual(out["category"], "memory")
        self.assertEqual(out["confidence"], 1.0); self.assertTrue(out["used_memory"])
        self.assertIn("past fix", FakeGroq.last_user)
        out2 = llm.analyze(inc, [])
        self.assertFalse(out2["used_memory"])  # cannot claim memory use with none recalled

    def test_incident_db_flow(self):
        iid = db.next_id()
        db.insert_incident({"id": iid, "title": "t", "description": "d", "service": "s", "environment": "production",
                            "severity": "P2", "category": "memory", "analysis": {"used_memory": False}})
        db.resolve_incident(iid, {"outcome": "worked"})
        self.assertEqual(db.get_incident(iid)["status"], "resolved")

    def test_missing_keys_raise_cleanly(self):
        from app import config
        config.GROQ_API_KEY = ""; llm._client = None
        with self.assertRaises(llm.LLMError): llm.analyze({"title": "t", "service": "s", "environment": "e", "description": "d"}, [])


if __name__ == "__main__":
    unittest.main()

# API reference
Base URL: your backend (e.g. `https://recallops-api.onrender.com`). Interactive Swagger UI: `/docs`.
All routes are under `/api`, JSON in/out. Errors: `{"detail": "..."}` (400/404/409/422 validation, 429 rate limit, 502 LLM failure).

| Method & path | Body | What it does |
|---|---|---|
| GET `/api/health` | – | Config flags only (never returns keys) |
| POST `/api/incidents` | `title`(5-140), `description`(20-4000), `service`, `environment` | **Hindsight recall** (+ optional **reflect**) → **Groq** JSON analysis → saved to the UI cache |
| GET `/api/incidents`, `/api/incidents/{id}` | – | History / detail |
| POST `/api/incidents/{id}/resolve` | `root_cause`, `resolution`, `outcome` (worked/partial/failed), `minutes_to_resolve?` | **Hindsight retain** of the verified postmortem |
| POST `/api/chat` | `message`, `incident_id?` | Recall → Groq answer grounded in recalled memory |
| POST `/api/memory/search` | `query` | Raw Hindsight recall (use it to prove persistence) |
| GET `/api/memory/insights` | – | Hindsight reflect over the whole bank |
| GET `/api/memory/activity` | – | Real log of every retain/recall/reflect call (latency, counts, snippets) |
| POST `/api/demo/compare` | same as create | Same incident via Groq with and without memory; stores nothing |
| GET `/api/analytics` | – | Counts for the dashboard |

## SDK calls used (hindsight-client, per Hindsight docs)
`Hindsight(base_url, api_key, timeout)`, `create_bank(bank_id, name, background)`, `retain(bank_id, content, context, tags)`,
`recall(bank_id, query, max_tokens, budget)` → `result.results[].text`, `reflect(bank_id, query, context, budget)` → `.text`.
Groq: `groq.Groq(api_key).chat.completions.create(model, messages, response_format={"type":"json_object"})`.

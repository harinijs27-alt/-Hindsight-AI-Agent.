# RecallOps AI – Intelligent Incident Response Agent
An incident-response agent that **remembers**. Every resolved incident (symptoms, root cause, fix, what failed) is stored in **Hindsight by Vectorize**; when a similar incident appears, the agent recalls it and **Groq** generates a recommendation grounded in that history.

![Dashboard](docs/screenshots/dashboard.png) <!-- TODO add screenshot -->
![Memory demo](docs/screenshots/demo.png) <!-- TODO add screenshot -->

## Stack
FastAPI (Python) · React + Vite · Groq (`llama-3.3-70b-versatile`, configurable) · Hindsight Cloud (`hindsight-client`) · GitHub · Render

## Architecture
```mermaid
flowchart LR
  U[Phone / Browser<br/>React UI] -->|HTTPS JSON| API[FastAPI backend]
  API -->|1 recall / reflect| H[(Hindsight Cloud<br/>memory bank)]
  API -->|2 prompt + recalled memories| G[Groq LLM]
  G -->|JSON analysis| API
  API -->|3 retain verified resolution| H
  API --- DB[(SQLite UI cache<br/>history, analytics, activity log)]
```
Keys live only in backend environment variables; the browser only knows `VITE_API_URL`.

## Hindsight memory workflow
1. **Report incident** → backend calls `recall()` with title/description/service. If ≥2 memories return it also calls `reflect()` for synthesized patterns.
2. Recalled memories + patterns go into the Groq prompt. The model must say whether memory changed its answer (`used_memory`); the backend forces it to `false` if nothing was recalled.
3. Engineer investigates, then **Resolve** → backend `retain()`s a postmortem narrative (service, symptoms, root cause, fix, outcome) with tags `service:*`, `category:*`, `outcome:*`. Failed fixes are stored too, so the agent learns what *not* to repeat.
4. Next similar incident → step 1 now returns that postmortem. Hindsight extracts facts asynchronously, so allow ~10–60 s between retain and a recall that should see it.

SQLite is only a UI cache. **Knowledge persists in Hindsight**; on free hosting the cache resets on redeploy, memory does not.

## Run it (no laptop needed): GitHub Codespaces from your phone
1. Open github.com in Chrome → *Desktop site* → your repo → **Code → Codespaces → Create**.
2. In the Codespaces terminal: `cp .env.example backend/.env` and edit `backend/.env` with real keys.
3. `cd backend && uvicorn app.main:app --reload --port 8000`
4. New terminal: `cd frontend && cp .env.example .env && npm run dev -- --host` (forward port 5173).
5. **Verify integrations (real keys):** `cd backend && python ../scripts/verify_integrations.py`

## Deploy on Render (all in mobile browser)
1. Push this repo to GitHub (GitHub mobile / web upload).
2. Render → **New → Blueprint** → connect GitHub → select repo. `render.yaml` creates `recallops-api` and `recallops-web`.
3. When prompted set secrets on **recallops-api**: `GROQ_API_KEY`, `HINDSIGHT_API_KEY`, `ALLOWED_ORIGINS` (= the web URL, e.g. `https://recallops-web.onrender.com`). `HINDSIGHT_BASE_URL`: copy from the Hindsight Cloud **Connect** page (docs show `https://api.hindsight.ai`; older pages show `https://api.hindsight.vectorize.io`).
4. On **recallops-web** set `VITE_API_URL` = the API URL (e.g. `https://recallops-api.onrender.com`), then redeploy it (Vite bakes this in at build time).
5. Test: open `<api>/api/health` (both flags true), then the web URL → **Demo** tab.
Free Render services sleep when idle; the first request can take ~50 s – open the API URL before presenting.

## Testing
- Offline unit tests (fake SDKs, no keys): `cd backend && python -m unittest discover -s tests -v`
- Live Hindsight + Groq round trip: `python scripts/verify_integrations.py`
- Manual: Demo tab, then Memory tab → search to see raw Hindsight results; the log lists every real call.

## Hackathon compliance: Band AI Desktop
The brief says Band AI Desktop is required in addition to Hindsight. **This project does not integrate Band and does not claim to.** I could not find a published description of that requirement, or any approved mobile alternative, for this event; the public listing I found describes Hack With Hyderabad 4.0 as an 8-hour in-person event. Ask the organizers in writing (a) what "Band AI Desktop" must do in a submission, (b) whether a desktop machine is provided on site, (c) whether any alternative is approved. Do not state an alternative is approved without their written answer.

## Manual configuration still required
- Hindsight Cloud account + API key + confirmed base URL; Groq API key (console.groq.com).
- Render (or similar) account; secrets set in the dashboard.
- Screenshots in `docs/screenshots/`.
- Band AI Desktop requirement (see above).
- Verify the Groq model id is still available (`GROQ_MODEL`).

## Known limits
Not verified live in the authoring sandbox (no network): Hindsight/Groq calls were tested only against fakes. Run `verify_integrations.py` before submitting. No user auth; the public deployment spends your Groq/Hindsight quota (basic per-IP rate limit included).

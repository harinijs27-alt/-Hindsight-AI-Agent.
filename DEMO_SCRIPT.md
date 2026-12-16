# 4-minute judge demo script
**Setup:** deployed app open on the phone; Hindsight Cloud dashboard open in another tab. Use a fresh bank id (e.g. `recallops-demo-1`) so memory starts empty.

1. **Pitch (20s)** – "On-call engineers re-debug the same outage. RecallOps remembers every incident with Hindsight and uses it next time."
2. **Demo tab → Interaction 1 (60s)** – Report & analyze payment-api OOM. Point at the banner: *no similar incidents recalled*. Tap **Confirm fix worked → store in Hindsight**. Show the **Memory tab** log: a real `retain` call with latency.
3. **Wait ~30 s**, then **Interaction 2 (60s)** – order-worker memory overflow (different service!). Banner now shows *Hindsight recalled N memories* and quotes the payment-api fix (LRU cache cap + memory limit). Store its resolution too.
4. **Interaction 3 (60s)** – tap **Compare**. Left: Groq alone (generic advice). Right: Groq + Hindsight, referencing both past incidents and the recurring "unbounded cache" pattern (plus the reflect insight).
5. **Proof (30s)** – Memory tab → search "out of memory" → raw Hindsight results. Mention memory survives restarts/redeploys because it lives in Hindsight, not the app.
6. **Close** – FastAPI + React, Groq inference, Hindsight retain/recall/reflect, no keys in the browser.

Honest caveat to say if asked: the incident text in the demo is pre-filled sample input; all outputs are live.

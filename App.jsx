import React, { useEffect, useState, useCallback } from "react";
import { api } from "./api.js";

const Spin = () => <span className="spin" />;
const Sev = ({ v }) => <span className={`sev ${v}`}>{v}</span>;
const Err = ({ msg }) => (msg ? <div className="err">⚠ {msg}</div> : null);

function useAsync() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = async (fn) => {
    setBusy(true); setError("");
    try { return await fn(); } catch (e) { setError(e.message); return null; } finally { setBusy(false); }
  };
  return { busy, error, run, setError };
}

function MemoryBanner({ a }) {
  if (a.memory_error) return <div className="err">Hindsight recall failed: {a.memory_error}. Analysis ran without memory.</div>;
  if (!a.memories_recalled) return <div className="mem none">🧠 Hindsight: no similar past incidents recalled (this is a first-of-its-kind incident).</div>;
  return (
    <div className="mem">
      🧠 <b>Hindsight recalled {a.memories_recalled} memor{a.memories_recalled === 1 ? "y" : "ies"}</b>
      {a.used_memory ? " — and the recommendation was changed by them." : " — but the model judged them not relevant."}
      {a.memory_influence && <div style={{ margin: "6px 0" }}>{a.memory_influence}</div>}
      {a.recalled_snippets.slice(0, 3).map((s, i) => <q key={i}>“{s.slice(0, 220)}{s.length > 220 ? "…" : ""}”</q>)}
      {a.reflect_insight && <div style={{ marginTop: 6 }}><b>Reflect insight:</b> {a.reflect_insight.slice(0, 400)}</div>}
    </div>
  );
}

function Analysis({ inc }) {
  const a = inc.analysis;
  return (
    <div className="card">
      <div className="row"><b>{inc.id}</b><Sev v={inc.severity} /><span className="pill">{inc.category}</span>
        <span className="pill">{inc.status}</span><span className="pill">confidence {(a.confidence * 100).toFixed(0)}%</span></div>
      <h3 style={{ marginTop: 8 }}>{inc.title}</h3>
      <MemoryBanner a={a} />
      <h3>Probable root cause</h3><p style={{ margin: 0, fontSize: 14 }}>{a.root_cause}</p>
      <h3 style={{ marginTop: 12 }}>Recommended steps</h3>
      <ol>{a.recommended_steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
      {a.prevention.length > 0 && (<><h3>Prevention</h3><ul>{a.prevention.map((s, i) => <li key={i}>{s}</li>)}</ul></>)}
    </div>
  );
}

function ResolveForm({ inc, onDone, defaults }) {
  const { busy, error, run } = useAsync();
  const [f, setF] = useState(defaults || { root_cause: "", resolution: "", outcome: "worked", minutes_to_resolve: "" });
  const [res, setRes] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const submit = async () => {
    const body = { ...f, minutes_to_resolve: f.minutes_to_resolve === "" ? null : Number(f.minutes_to_resolve) };
    const r = await run(() => api.resolve(inc.id, body));
    if (r) { setRes(r); onDone && onDone(r.incident); }
  };
  if (res) return res.memory.ok
    ? <div className="info">✅ Stored in Hindsight in {res.memory.latency_ms} ms. Hindsight extracts facts in the background, so similar incidents can recall it within seconds to a minute.</div>
    : <div className="err">Incident marked resolved, but Hindsight storage failed: {res.memory.error}</div>;
  return (
    <div className="card"><h3>Resolve &amp; teach the agent</h3>
      <label>Actual root cause</label><textarea value={f.root_cause} onChange={set("root_cause")} />
      <label>Resolution applied</label><textarea value={f.resolution} onChange={set("resolution")} />
      <div className="row"><div style={{ flex: 1 }}><label>Outcome</label>
        <select value={f.outcome} onChange={set("outcome")}><option value="worked">Fix worked</option><option value="partial">Partially worked</option><option value="failed">Failed</option></select></div>
        <div style={{ flex: 1 }}><label>Minutes to resolve</label><input type="number" min="0" value={f.minutes_to_resolve} onChange={set("minutes_to_resolve")} /></div></div>
      <Err msg={error} />
      <button className="btn" disabled={busy} onClick={submit} style={{ marginTop: 12 }}>{busy && <Spin />}Save to Hindsight memory</button>
    </div>
  );
}

function Dashboard({ go }) {
  const [a, setA] = useState(null); const [inc, setInc] = useState([]); const [err, setErr] = useState("");
  useEffect(() => { Promise.all([api.analytics(), api.incidents()]).then(([x, y]) => { setA(x); setInc(y); }).catch((e) => setErr(e.message)); }, []);
  if (err) return <Err msg={err} />;
  if (!a) return <p><Spin />Loading…</p>;
  const Bars = ({ data }) => { const max = Math.max(1, ...Object.values(data)); return Object.keys(data).length ? Object.entries(data).map(([k, v]) => (
    <div className="bar" key={k}><span className="t">{k}</span><span className="f" style={{ width: `${(v / max) * 60}%` }} /><span className="c">{v}</span></div>)) : <span className="muted">No data yet</span>; };
  return (<>
    <h2>Dashboard</h2>
    <div className="grid stats">
      {[["Total incidents", a.total], ["Open", a.open], ["Memory-assisted", a.memory_assisted], ["Hindsight retains / recalls", `${a.memory_retains} / ${a.memory_recalls}`]].map(([l, n]) => (
        <div className="card stat" key={l}><div className="n">{n}</div><div className="l">{l}</div></div>))}
    </div>
    <div className="grid two" style={{ marginTop: 12 }}>
      <div className="card"><h3>By severity</h3><Bars data={a.by_severity} /></div>
      <div className="card"><h3>By category</h3><Bars data={a.by_category} /></div>
    </div>
    <div className="card" style={{ marginTop: 12 }}><h3>Recent incidents</h3>
      {inc.slice(0, 5).map((i) => (<div className="item" key={i.id} onClick={() => go("history")}><div className="row"><b>{i.id}</b><Sev v={i.severity} /><span className="muted">{i.service} · {i.status}</span></div><div style={{ fontSize: 14 }}>{i.title}</div></div>))}
      {!inc.length && <span className="muted">No incidents yet. Report one or run the Memory Demo.</span>}
    </div>
    {a.avg_minutes_to_resolve != null && <p className="muted">Average resolution time: {a.avg_minutes_to_resolve} min</p>}
  </>);
}

function NewIncident({ initial, onCreated }) {
  const { busy, error, run } = useAsync();
  const [f, setF] = useState(initial || { title: "", description: "", service: "", environment: "production" });
  const [inc, setInc] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const submit = async () => { const r = await run(() => api.create(f)); if (r) { setInc(r); onCreated && onCreated(r); } };
  return (<>
    <h2>Report incident</h2>
    <div className="card">
      <label>Title (min 5 chars)</label><input value={f.title} onChange={set("title")} maxLength={140} />
      <label>Service</label><input value={f.service} onChange={set("service")} placeholder="payment-api" />
      <label>Environment</label><select value={f.environment} onChange={set("environment")}><option>production</option><option>staging</option><option>development</option></select>
      <label>What happened? (min 20 chars)</label><textarea value={f.description} onChange={set("description")} maxLength={4000} />
      <Err msg={error} />
      <button className="btn" disabled={busy} onClick={submit} style={{ marginTop: 12 }}>{busy && <Spin />}{busy ? "Recalling memory & analyzing…" : "Analyze with RecallOps"}</button>
    </div>
    {inc && <div style={{ marginTop: 12 }}><Analysis inc={inc} /><div style={{ marginTop: 12 }}><ResolveForm inc={inc} /></div></div>}
  </>);
}

function History() {
  const [items, setItems] = useState(null); const [sel, setSel] = useState(null); const [err, setErr] = useState("");
  const load = useCallback(() => api.incidents().then(setItems).catch((e) => setErr(e.message)), []);
  useEffect(() => { load(); }, [load]);
  if (err) return <Err msg={err} />;
  if (!items) return <p><Spin />Loading…</p>;
  if (sel) { const i = items.find((x) => x.id === sel); return (<>
    <button className="btn alt" onClick={() => setSel(null)}>← Back</button><div style={{ height: 10 }} />
    <Analysis inc={i} />
    {i.resolution && <div className="card" style={{ marginTop: 12 }}><h3>Resolution ({i.resolution.outcome})</h3><p style={{ fontSize: 14 }}><b>Root cause:</b> {i.resolution.root_cause}</p><p style={{ fontSize: 14 }}><b>Fix:</b> {i.resolution.resolution}</p>
      <span className={`pill ${i.resolution.retained_in_hindsight ? "ok" : "bad"}`}>{i.resolution.retained_in_hindsight ? "stored in Hindsight" : "not stored in Hindsight"}</span></div>}
    {i.status === "open" && <div style={{ marginTop: 12 }}><ResolveForm inc={i} onDone={load} /></div>}
  </>); }
  return (<><h2>Incident history</h2><div className="card">
    {items.map((i) => (<div className="item" key={i.id} onClick={() => setSel(i.id)}><div className="row"><b>{i.id}</b><Sev v={i.severity} /><span className="pill">{i.status}</span>{i.analysis?.used_memory && <span className="pill ok">🧠 memory-assisted</span>}</div>
      <div style={{ fontSize: 14 }}>{i.title}</div><div className="muted">{i.service} · {i.environment} · {i.created_at.slice(0, 16).replace("T", " ")}</div></div>))}
    {!items.length && <span className="muted">No incidents yet.</span>}</div></>);
}

function Assistant() {
  const { busy, error, run } = useAsync();
  const [msgs, setMsgs] = useState([{ r: "a", t: "Hi, I'm RecallOps. Ask me about an outage and I'll check Hindsight for similar past incidents first." }]);
  const [text, setText] = useState("");
  const send = async () => {
    const m = text.trim(); if (m.length < 2) return; setText(""); setMsgs((x) => [...x, { r: "u", t: m }]);
    const r = await run(() => api.chat({ message: m }));
    if (r) setMsgs((x) => [...x, { r: "a", t: r.answer, meta: r }]);
  };
  return (<><h2>AI assistant</h2><div className="card"><div className="chat">
    {msgs.map((m, i) => (<div key={i} className={`msg ${m.r}`}>{m.t}{m.meta && <div className="muted" style={{ marginTop: 6 }}>🧠 {m.meta.memories_recalled} memories recalled{m.meta.memory_error ? ` (error: ${m.meta.memory_error})` : ""}</div>}</div>))}
    {busy && <div className="msg a"><Spin />Thinking…</div>}</div>
    <Err msg={error} />
    <div className="row"><input style={{ flex: 1 }} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === "Enter" && send()} placeholder="Server keeps running out of memory…" maxLength={2000} />
      <button className="btn" disabled={busy} onClick={send}>Send</button></div></div></>);
}

function MemoryPanel() {
  const [acts, setActs] = useState([]); const [q, setQ] = useState(""); const [res, setRes] = useState(null); const [ins, setIns] = useState(null);
  const s = useAsync(); const i = useAsync();
  const load = () => api.activity().then(setActs).catch(() => {});
  useEffect(() => { load(); }, []);
  return (<><h2>Memory activity</h2><div className="grid two">
    <div className="card"><h3>Search Hindsight directly</h3>
      <div className="row"><input style={{ flex: 1 }} value={q} onChange={(e) => setQ(e.target.value)} placeholder="out of memory crash" />
        <button className="btn" disabled={s.busy || q.trim().length < 2} onClick={async () => { const r = await s.run(() => api.search(q)); if (r) { setRes(r); load(); } }}>{s.busy && <Spin />}Recall</button></div>
      <Err msg={s.error} />
      {res && (res.ok ? (res.memories.length ? <ul>{res.memories.map((m, k) => <li key={k} style={{ fontSize: 13 }}>{m}</li>)}</ul> : <p className="muted">No memories found yet (fact extraction can take up to a minute).</p>) : <Err msg={res.error} />)}
      <button className="btn alt" style={{ marginTop: 12 }} disabled={i.busy} onClick={async () => { const r = await i.run(() => api.insights()); if (r) { setIns(r); load(); } }}>{i.busy && <Spin />}Reflect: summarize learned patterns</button>
      <Err msg={i.error} />{ins && (ins.ok ? <p style={{ fontSize: 14, whiteSpace: "pre-wrap" }}>{ins.text || "No insights yet."}</p> : <Err msg={ins.error} />)}</div>
    <div className="card"><div className="row" style={{ justifyContent: "space-between" }}><h3>Live Hindsight log</h3><button className="btn alt" onClick={load}>Refresh</button></div>
      {acts.map((a) => (<div className="act" key={a.id}><span className={`k ${a.kind}`}>{a.kind}</span>{a.ok ? "" : "❌ "}{a.detail}<div className="muted">{a.ts.slice(11, 19)} UTC · {a.count} item(s) · {a.latency_ms} ms</div></div>))}
      {!acts.length && <span className="muted">No memory operations yet.</span>}</div></div></>);
}

/* ---- Guided demo. The scenarios below are only INPUT incidents typed for you;
   every analysis, recall and recommendation shown is produced live by Groq + Hindsight. ---- */
const SCEN = [
  { title: "payment-api crashed with OutOfMemoryError after release", service: "payment-api", environment: "production",
    description: "payment-api pods crash repeatedly with java.lang.OutOfMemoryError: Java heap space. Heap climbs steadily after each deploy until the container is OOMKilled (exit code 137). Started after release v2.8, which added an in-memory session cache.",
    fix: { root_cause: "Unbounded in-memory session cache introduced in v2.8 exhausted the JVM heap.", resolution: "Rolled back to v2.7, then re-released with an LRU-evicting session cache capped at 10k entries and raised the container memory limit from 1Gi to 2Gi.", outcome: "worked", minutes_to_resolve: 42 } },
  { title: "order-worker keeps restarting - memory overflow", service: "order-worker", environment: "production",
    description: "order-worker pods restart every ~15 minutes. Memory graph is a sawtooth that ends in OOMKilled (137). We recently added a product-catalog cache to speed up pricing lookups.",
    fix: { root_cause: "Catalog cache had no TTL or size cap, and a DB cursor leaked on the retry path.", resolution: "Added TTL and max-size to the cache, closed the cursor in a finally block, and added a memory-usage alert at 80%.", outcome: "worked", minutes_to_resolve: 25 } },
  { title: "search-indexer node crashed with high memory during reindex", service: "search-indexer", environment: "staging",
    description: "search-indexer on staging crashed overnight; logs show heap out of memory during the bulk reindex job. A new in-memory deduplication map was added last week.", fix: null },
];

function Demo() {
  const [step, setStep] = useState({}); const [cmp, setCmp] = useState(null);
  const { busy, error, run } = useAsync(); const [on, setOn] = useState(null);
  const strip = (s) => { const { fix, ...rest } = s; return rest; };
  const doIncident = async (n) => { setOn(n); const r = await run(() => api.create(strip(SCEN[n]))); if (r) setStep((x) => ({ ...x, [n]: { inc: r } })); setOn(null); };
  const doResolve = async (n) => { setOn("r" + n); const r = await run(() => api.resolve(step[n].inc.id, SCEN[n].fix)); if (r) setStep((x) => ({ ...x, [n]: { ...x[n], saved: r.memory } })); setOn(null); };
  const doCompare = async () => { setOn("c"); const r = await run(() => api.compare(strip(SCEN[2]))); if (r) setCmp(r); setOn(null); };
  const Btn = ({ k, onClick, children, disabled }) => <button className="btn" disabled={busy || disabled} onClick={onClick}>{on === k && <Spin />}{children}</button>;
  return (<><h2>Memory learning demo</h2>
    <div className="info">Three similar memory-overflow incidents run through the real pipeline. Sample incident text is pre-filled; all analysis and recall below is live output from Groq and Hindsight. After each “store” step, wait ~10–60 s for Hindsight to finish extracting facts before the next incident.</div>
    <Err msg={error} />
    {[0, 1].map((n) => (<div className="card" style={{ marginBottom: 12 }} key={n}>
      <h3>Interaction {n + 1}: {SCEN[n].service}</h3><p className="muted">{SCEN[n].description}</p>
      <div className="row"><Btn k={n} onClick={() => doIncident(n)} disabled={n > 0 && !step[n - 1]?.saved?.ok}>Report &amp; analyze</Btn>
        {step[n]?.inc && <Btn k={"r" + n} onClick={() => doResolve(n)} disabled={!!step[n].saved}>Confirm fix worked → store in Hindsight</Btn>}</div>
      {step[n]?.inc && <div style={{ marginTop: 10 }}><Analysis inc={step[n].inc} /></div>}
      {step[n]?.saved && (step[n].saved.ok ? <div className="info">✅ Stored in Hindsight ({step[n].saved.latency_ms} ms)</div> : <Err msg={step[n].saved.error} />)}</div>))}
    <div className="card"><h3>Interaction 3: {SCEN[2].service} — with vs without memory</h3><p className="muted">{SCEN[2].description}</p>
      <div className="row"><Btn k="c" onClick={doCompare} disabled={!step[1]?.saved?.ok}>Compare (nothing is stored)</Btn><Btn k={2} onClick={() => doIncident(2)} disabled={!step[1]?.saved?.ok}>Report as real incident</Btn></div>
      {!step[1]?.saved?.ok && <p className="muted">Complete Interactions 1 and 2 first.</p>}
      {cmp && <div className="grid two" style={{ marginTop: 10 }}>
        {[["Without memory", cmp.without_memory], ["With Hindsight memory", cmp.with_memory]].map(([t, a]) => (<div className="card" key={t}><h3>{t}</h3><MemoryBanner a={a} /><p style={{ fontSize: 14 }}><b>Root cause:</b> {a.root_cause}</p><ol>{a.recommended_steps.map((s, i) => <li key={i}>{s}</li>)}</ol></div>))}</div>}
      {step[2]?.inc && <div style={{ marginTop: 10 }}><Analysis inc={step[2].inc} /></div>}</div></>);
}

const TABS = [["dashboard", "📊", "Dashboard"], ["new", "➕", "Report"], ["history", "🗂", "History"], ["chat", "💬", "Assistant"], ["memory", "🧠", "Memory"], ["demo", "🎬", "Demo"]];

export default function App() {
  const [tab, setTab] = useState("dashboard"); const [h, setH] = useState(null);
  useEffect(() => { api.health().then(setH).catch(() => setH({ status: "down" })); }, []);
  return (<div className="app">
    <header className="top"><div className="brand">Recall<span>Ops</span> AI</div>
      <div className="row">{h && <><span className={`pill ${h.groq_configured ? "ok" : "bad"}`}>Groq</span><span className={`pill ${h.hindsight_configured ? "ok" : "bad"}`}>Hindsight</span>{h.status === "down" && <span className="pill bad">API offline</span>}</>}</div></header>
    <nav className="tabs">{TABS.map(([k, ic, l]) => <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}><span>{ic}</span>{l}</button>)}</nav>
    <main>
      {tab === "dashboard" && <Dashboard go={setTab} />}
      {tab === "new" && <NewIncident />}
      {tab === "history" && <History />}
      {tab === "chat" && <Assistant />}
      {tab === "memory" && <MemoryPanel />}
      {tab === "demo" && <Demo />}
    </main></div>);
}

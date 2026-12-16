const BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

async function req(path, opts = {}) {
  let res;
  try {
    res = await fetch(BASE + path, {
      headers: { "Content-Type": "application/json" },
      ...opts,
      body: opts.body ? JSON.stringify(opts.body) : undefined,
    });
  } catch {
    throw new Error("Cannot reach the API. Check VITE_API_URL / that the backend is running.");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = data.detail;
    const msg = Array.isArray(d) ? d.map((e) => `${e.loc?.slice(-1)[0]}: ${e.msg}`).join("; ") : d;
    throw new Error(msg || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  health: () => req("/api/health"),
  analytics: () => req("/api/analytics"),
  incidents: () => req("/api/incidents"),
  create: (b) => req("/api/incidents", { method: "POST", body: b }),
  resolve: (id, b) => req(`/api/incidents/${id}/resolve`, { method: "POST", body: b }),
  chat: (b) => req("/api/chat", { method: "POST", body: b }),
  search: (query) => req("/api/memory/search", { method: "POST", body: { query } }),
  insights: () => req("/api/memory/insights"),
  activity: () => req("/api/memory/activity"),
  compare: (b) => req("/api/demo/compare", { method: "POST", body: b }),
};

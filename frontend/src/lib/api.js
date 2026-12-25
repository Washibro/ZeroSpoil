export const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000").replace(/\/+$/, "");
export const TOKEN_KEY = "zerospoil_jwt_token";

export function getStoredToken() {
  try {
    return localStorage.getItem(TOKEN_KEY) || "";
  } catch {
    return "";
  }
}

export function setStoredToken(token) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {}
}

let onUnauthorized = null;
export function registerUnauthorizedHandler(fn) {
  onUnauthorized = fn;
}

async function request(path, options = {}) {
  const token = getStoredToken();
  const headers = { ...(options.headers || {}) };
  if (token && !headers.Authorization) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (res.status === 401 && !path.startsWith("/api/auth/") && onUnauthorized) {
    onUnauthorized();
  }
  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      message = data.detail || message;
    } catch {
      const txt = await res.text().catch(() => "");
      if (txt) message = txt;
    }
    const err = new Error(message);
    err.status = res.status;
    throw err;
  }
  return res.json();
}

export const api = {
  // Auth
  health: () => request("/api/health"),
  register: (payload) =>
    request("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  login: (payload) =>
    request("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  googleAuth: (credential) =>
    request("/api/auth/google", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ credential }),
    }),
  demoLogin: (role = "manager") =>
    request("/api/auth/demo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ role }),
    }),
  me: () => request("/api/auth/me"),
  changePassword: (current_password, new_password) =>
    request("/api/auth/change-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ current_password, new_password }),
    }),

  // Core Operations
  getOverview: () => request("/api/overview"),
  getWeather: () => request("/api/weather/dhaka"),
  getBatches: (storeCode = "", status = "") => {
    const params = new URLSearchParams();
    if (storeCode) params.set("store_code", storeCode);
    if (status) params.set("status_filter", status);
    const qs = params.toString();
    return request(`/api/batches${qs ? `?${qs}` : ""}`);
  },
  applyBatchMarkdown: (batchCode, discountPct) =>
    request(`/api/batches/${encodeURIComponent(batchCode)}/markdown`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ discount_pct: discountPct }),
    }),
  lookupBatchQr: (token) => request(`/api/batches/qr/${encodeURIComponent(token)}`),
  getProposals: () => request("/api/proposals"),
  decideProposal: (proposalId, decision, reason = "") =>
    request(`/api/proposals/${proposalId}/decide`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision, reason: reason || undefined }),
    }),
  getForecasts: () => request("/api/forecasts"),
  runAgentPipeline: () => request("/api/agents/run-pipeline", { method: "POST" }),
  getAuditLog: (limit = 20) => request(`/api/agents/audit-log?limit=${limit}`),

  // Circular Recovery
  getRecoveryPartners: () => request("/api/recovery/partners"),
  getRecoveryDispatches: () => request("/api/recovery/dispatches"),
  proposeRecoveryDispatch: (batch_code, partner_id, notes = "") =>
    request("/api/recovery/dispatches", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ batch_code, partner_id, notes }),
    }),
  approveRecoveryDispatch: (id, action) =>
    request(`/api/recovery/dispatches/${id}/approve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action }),
    }),
  confirmRecoveryPickup: (id) =>
    request(`/api/recovery/dispatches/${id}/confirm-pickup`, { method: "POST" }),

  // Map & Leaderboard
  getMapNetwork: () => request("/api/map/network"),
  getLeaderboard: (entityType = "all") => request(`/api/leaderboard?entity_type=${entityType}`),

  // Telegram Alerts
  getTelegramAlerts: () => request("/api/alerts/telegram"),
  proposeTelegramAlert: (payload) =>
    request("/api/alerts/telegram/propose", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  decideTelegramAlert: (id, decision) =>
    request(`/api/alerts/telegram/${id}/decide`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision }),
    }),

  // Benchmark & Emissions
  getBenchmark: () => request("/api/simulation/benchmark"),
  getEmissions: () => request("/api/emissions/summary"),

  // Vision
  getVisionPresets: () => request("/api/vision/presets"),
  analyzeVision: ({ presetId, batchCode, useGemini, file, edgeTelemetry, qrProductName, naturallyBrownSkin }) => {
    const form = new FormData();
    if (presetId) form.append("preset_id", presetId);
    if (batchCode) form.append("batch_code", batchCode);
    form.append("use_gemini", useGemini ? "true" : "false");
    if (edgeTelemetry) form.append("edge_telemetry_json", JSON.stringify(edgeTelemetry));
    if (qrProductName) form.append("qr_product_name", qrProductName);
    if (typeof naturallyBrownSkin === "boolean") {
      form.append("naturally_brown_skin", naturallyBrownSkin ? "true" : "false");
    }
    if (file) form.append("file", file);
    return request("/api/vision/analyze", { method: "POST", body: form });
  },

  // Streaming SSE RAG
  askZeroSpoilStream: async (question, { onMeta, onToken, onDone, signal } = {}) => {
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}/api/ask/stream`, {
      method: "POST",
      signal,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ question }),
    });
    if (!res.ok || !res.body) {
      throw new Error(`Streaming failed (HTTP ${res.status})`);
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop() || "";
      for (const rawEvent of parts) {
        const line = rawEvent.trim();
        if (!line.startsWith("data:")) continue;
        const payload = JSON.parse(line.slice(5).trim());
        if (payload.type === "meta" && onMeta) onMeta(payload);
        else if (payload.type === "token" && onToken) onToken(payload.text);
        else if (payload.type === "done" && onDone) onDone(payload);
      }
    }
  },

  // Public /docs
  getPublicDocs: () => request("/api/public-docs"),
  getPublicDocsAdmin: (adminKey = "") =>
    request("/api/public-docs/admin", {
      headers: adminKey ? { "X-Admin-Key": adminKey } : {},
    }),
  updatePublicDocsAdmin: (payload, adminKey = "") =>
    request("/api/public-docs/admin", {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        ...(adminKey ? { "X-Admin-Key": adminKey } : {}),
      },
      body: JSON.stringify(payload),
    }),

  // Export Helpers (authenticated download via blob)
  downloadManifest: async (type = "excel") => {
    const path = type === "pdf" ? "/api/dispatch/export/pdf" : "/api/dispatch/export/excel";
    const filename =
      type === "pdf" ? "ZeroSpoil_Dhaka_Driver_Manifest.pdf" : "ZeroSpoil_Dhaka_Dispatch_Manifest.xlsx";
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}${path}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new Error(`Export failed (${res.status})`);
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  },

  getMcpInfo: () => request("/api/mcp/info"),
  swaggerDocsUrl: `${API_BASE}/docs`,
};

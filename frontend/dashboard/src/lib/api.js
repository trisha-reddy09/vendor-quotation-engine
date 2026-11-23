import { clearSession, getSession } from "./auth";

// Small wrapper around fetch() for the FastAPI backend.
// The base URL comes from NEXT_PUBLIC_API_URL (see .env.example).

export const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export class ApiError extends Error {
  constructor(message, status, detail) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

// FastAPI errors come back as {detail: {...}} or {detail: [...]} (validation).
function readableError(body, status) {
  const detail = body && body.detail;
  if (!detail) return `Request failed (${status})`;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d) => `${(d.loc || []).slice(1).join(".")}: ${d.msg}`)
      .join("; ");
  }
  return detail.message || `Request failed (${status})`;
}

export async function apiFetch(path, options = {}) {
  let response;
  // FormData uploads must let the browser set the multipart boundary header.
  const isForm = typeof FormData !== "undefined" && options.body instanceof FormData;
  const token = getSession()?.access_token;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers: {
        ...(isForm ? {} : { "Content-Type": "application/json" }),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(options.headers || {}),
      },
    });
  } catch {
    throw new ApiError(
      `Cannot reach the API at ${API_URL}. Is the FastAPI server running?`,
      0
    );
  }

  const body = response.status === 204 ? null : await response.json().catch(() => null);
  // Expired or revoked token: drop the session; AuthGuard sends the user to /login.
  if (response.status === 401 && token) clearSession();
  if (!response.ok) {
    throw new ApiError(readableError(body, response.status), response.status, body);
  }
  return body;
}

// PostgreSQL DECIMAL values arrive as strings ("76500.00"); turn them into numbers.
export function toQuote(row) {
  return {
    ...row,
    total_amount: row.total_amount == null ? null : Number(row.total_amount),
  };
}

export const api = {
  login: (email, password) =>
    apiFetch("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ username: email, password }).toString(),
    }),
  signup: (data) => apiFetch("/signup", { method: "POST", body: JSON.stringify(data) }),
  plans: () => apiFetch("/plans"),
  tenant: () => apiFetch("/tenant"),
  changePlan: (planCode) =>
    apiFetch("/tenant/plan", { method: "PUT", body: JSON.stringify({ plan_code: planCode }) }),
  analyticsSummary: () => apiFetch("/analytics/summary"),
  spendByVendor: () => apiFetch("/analytics/spend-by-vendor"),
  monthly: () => apiFetch("/analytics/monthly"),
  savings: () => apiFetch("/analytics/savings"),
  erpPreview: (rfqId) => apiFetch(`/erp/purchase-orders/${rfqId}`),
  erpExport: (rfqId) => apiFetch(`/erp/purchase-orders/${rfqId}/export`, { method: "POST" }),
  erpExports: () => apiFetch("/erp/exports"),
  users: () => apiFetch("/users"),
  createUser: (data) => apiFetch("/users", { method: "POST", body: JSON.stringify(data) }),
  updateUser: (id, data) => apiFetch(`/users/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  vendors: () => apiFetch("/vendors/"),
  createVendor: (data) =>
    apiFetch("/vendors/", { method: "POST", body: JSON.stringify(data) }),
  deleteVendor: (id) => apiFetch(`/vendors/${id}`, { method: "DELETE" }),
  vendor: (id) => apiFetch(`/vendors/${id}`),
  vendorQuotes: async (id) => (await apiFetch(`/vendors/${id}/quotes`)).map(toQuote),
  vendorPerformance: (id) => apiFetch(`/vendors/${id}/performance`),
  vendorDeliveries: (id) => apiFetch(`/vendors/${id}/deliveries`),
  addDelivery: (id, data) =>
    apiFetch(`/vendors/${id}/deliveries`, { method: "POST", body: JSON.stringify(data) }),
  performance: () => apiFetch("/performance"),
  rfqs: () => apiFetch("/rfqs/"),
  rfq: (id) => apiFetch(`/rfqs/${id}`),
  createRfq: (data) => apiFetch("/rfqs/", { method: "POST", body: JSON.stringify(data) }),
  rfqRanking: async (id, weights) => {
    const data = await apiFetch(`/rfqs/${id}/ranking${weightQuery(weights)}`);
    return { ...data, results: data.results.map(toQuote) };
  },
  addRfqQuote: (id, data) =>
    apiFetch(`/rfqs/${id}/quotes`, { method: "POST", body: JSON.stringify(data) }),
  awardRfq: (id, quoteId) =>
    apiFetch(`/rfqs/${id}/award`, { method: "POST", body: JSON.stringify({ quote_id: quoteId }) }),
  setRfqStatus: (id, status) =>
    apiFetch(`/rfqs/${id}/status`, { method: "PATCH", body: JSON.stringify({ status }) }),
  extractionStatus: () => apiFetch("/extraction/status"),
  extractionSamples: () => apiFetch("/extraction/samples"),
  extractSample: (name, useLlm = true) =>
    apiFetch(`/extraction/samples/${encodeURIComponent(name)}?use_llm=${useLlm}`, { method: "POST" }),
  extractPdf: (file, useLlm = true) => {
    const body = new FormData();
    body.append("file", file);
    return apiFetch(`/extraction/pdf?use_llm=${useLlm}`, { method: "POST", body });
  },
  extractionLogs: () => apiFetch("/extraction/logs"),
  saveExtraction: (id, data) =>
    apiFetch(`/extraction/${id}/save`, { method: "POST", body: JSON.stringify(data) }),
  rejectExtraction: (id) => apiFetch(`/extraction/${id}/reject`, { method: "POST" }),
  quoteComparison: async () => (await apiFetch("/quotes/comparison")).map(toQuote),
  // weights: {price, lead_time, payment_terms, validity}; omitted keys use server defaults
  rankedQuotes: async (weights) => {
    const data = await apiFetch(`/rankings/quotes${weightQuery(weights)}`);
    return { ...data, results: data.results.map(toQuote) };
  },
  rankingProfiles: () => apiFetch("/rankings/profiles"),
  createRankingProfile: (data) =>
    apiFetch("/rankings/profiles", { method: "POST", body: JSON.stringify(data) }),
  rankedVendors: async (weights) => {
    const data = await apiFetch(`/rankings/vendors${weightQuery(weights)}`);
    return { ...data, results: data.results.map(toQuote) };
  },
};

function weightQuery(weights) {
  if (!weights) return "";
  const params = new URLSearchParams();
  Object.entries(weights).forEach(([k, v]) => v != null && params.set(k, String(v)));
  const qs = params.toString();
  return qs ? `?${qs}` : "";
}

// Download a protected file (CSV report): fetch with the token, then save the blob.
export async function downloadFile(path, filename) {
  const token = getSession()?.access_token;
  const res = await fetch(`${API_URL}${path}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!res.ok) throw new ApiError(`Download failed (${res.status})`, res.status);
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

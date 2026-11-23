import { api, apiFetch, toQuote } from "../src/lib/api";
import { getSession, saveSession } from "../src/lib/auth";

function mockFetch(status, body) {
  global.fetch = jest.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    json: () => Promise.resolve(body),
  });
}

beforeEach(() => {
  localStorage.clear();
  saveSession({
    access_token: "abc.def.ghi",
    expires_at: new Date(Date.now() + 3_600_000).toISOString(),
    user: { id: 1, email: "p@test.example", full_name: "P", role: "procurement" },
  });
});

it("sends the bearer token and JSON headers", async () => {
  mockFetch(200, []);
  await api.vendors();
  const [url, options] = global.fetch.mock.calls[0];
  expect(url).toBe("http://localhost:8000/vendors/");
  expect(options.headers.Authorization).toBe("Bearer abc.def.ghi");
  expect(options.headers["Content-Type"]).toBe("application/json");
});

it("turns FastAPI validation errors into one readable message", async () => {
  mockFetch(422, { detail: [{ loc: ["body", "vendor_name"], msg: "String should have at least 2 characters" }] });
  await expect(apiFetch("/vendors/", { method: "POST" })).rejects.toThrow(
    "vendor_name: String should have at least 2 characters"
  );
});

it("uses the message of our standard error responses", async () => {
  mockFetch(409, { detail: { error: "conflict", message: "A vendor named 'X' already exists" } });
  await expect(apiFetch("/vendors/", { method: "POST" })).rejects.toThrow("A vendor named 'X' already exists");
});

it("signs the user out when the token is rejected", async () => {
  mockFetch(401, { detail: { message: "Session expired" } });
  await expect(api.vendors()).rejects.toThrow("Session expired");
  expect(getSession()).toBeNull();
});

it("explains when the API server is down", async () => {
  global.fetch = jest.fn().mockRejectedValue(new TypeError("Failed to fetch"));
  await expect(api.vendors()).rejects.toThrow("Cannot reach the API");
});

it("does not set a JSON content type for file uploads", async () => {
  mockFetch(200, {});
  await api.extractPdf(new Blob(["%PDF"]), false);
  const [url, options] = global.fetch.mock.calls[0];
  expect(url).toContain("/extraction/pdf?use_llm=false");
  expect(options.headers["Content-Type"]).toBeUndefined();
});

it("converts DECIMAL strings from PostgreSQL into numbers", () => {
  expect(toQuote({ total_amount: "76500.00" }).total_amount).toBe(76500);
  expect(toQuote({ total_amount: null }).total_amount).toBeNull();
});

it("builds ranking weight query strings", async () => {
  mockFetch(200, { results: [], weights: {} });
  await api.rankedVendors({ price: 70, lead_time: 10, validity: null });
  expect(global.fetch.mock.calls[0][0]).toBe("http://localhost:8000/rankings/vendors?price=70&lead_time=10");
});

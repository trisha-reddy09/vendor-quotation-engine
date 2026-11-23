// Every API helper must call the right endpoint with the right HTTP method.
import { api } from "../src/lib/api";

beforeEach(() => {
  global.fetch = jest.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: () => Promise.resolve({ results: [], weights: {} }),
  });
});

const call = () => {
  const [url, options] = global.fetch.mock.calls[0];
  return [options.method || "GET", url.replace("http://localhost:8000", "")];
};

test.each([
  ["createVendor", [{ vendor_name: "X" }], "POST", "/vendors/"],
  ["deleteVendor", [5], "DELETE", "/vendors/5"],
  ["vendorPerformance", [5], "GET", "/vendors/5/performance"],
  ["addDelivery", [5, {}], "POST", "/vendors/5/deliveries"],
  ["rfq", [3], "GET", "/rfqs/3"],
  ["createRfq", [{}], "POST", "/rfqs/"],
  ["addRfqQuote", [3, {}], "POST", "/rfqs/3/quotes"],
  ["awardRfq", [3, 9], "POST", "/rfqs/3/award"],
  ["setRfqStatus", [3, "closed"], "PATCH", "/rfqs/3/status"],
  ["rfqRanking", [3, { price: 50 }], "GET", "/rfqs/3/ranking?price=50"],
  ["rankingProfiles", [], "GET", "/rankings/profiles"],
  ["createRankingProfile", [{}], "POST", "/rankings/profiles"],
  ["extractSample", ["a b.pdf", false], "POST", "/extraction/samples/a%20b.pdf?use_llm=false"],
  ["saveExtraction", [7, {}], "POST", "/extraction/7/save"],
  ["rejectExtraction", [7], "POST", "/extraction/7/reject"],
  ["signup", [{}], "POST", "/signup"],
  ["changePlan", ["basic"], "PUT", "/tenant/plan"],
  ["updateUser", [2, { role: "sales" }], "PATCH", "/users/2"],
  ["erpExport", [3], "POST", "/erp/purchase-orders/3/export"],
  ["analyticsSummary", [], "GET", "/analytics/summary"],
])("api.%s -> %s %s", async (name, args, method, path) => {
  await api[name](...args);
  expect(call()).toEqual([method, path]);
});

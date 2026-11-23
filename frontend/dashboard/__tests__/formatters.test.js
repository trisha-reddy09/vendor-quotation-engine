import { formatDate, formatRupees } from "../src/lib/formatters";

describe("formatRupees", () => {
  it("uses Indian digit grouping", () => {
    expect(formatRupees(120000)).toBe("Rs. 1,20,000");
    expect(formatRupees(12345678)).toBe("Rs. 1,23,45,678");
  });

  it("shows whole rupees (averages are rounded)", () => {
    expect(formatRupees(15915.5)).toBe("Rs. 15,916");
  });
});

describe("formatDate", () => {
  it("turns ISO dates into day-month-year", () => {
    expect(formatDate("2026-08-03")).toBe("03-08-2026");
    expect(formatDate("2026-08-03T10:00:00")).toBe("03-08-2026");
  });

  it("shows a dash for missing dates", () => {
    expect(formatDate(null)).toBe("-");
    expect(formatDate(undefined)).toBe("-");
  });
});

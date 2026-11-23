"use client";

import { useState } from "react";
import { api, downloadFile } from "../../src/lib/api";
import { useApi } from "../../src/lib/useApi";
import { formatRupees } from "../../src/lib/formatters";
import { ErrorBox, Loading } from "../../components/StatusMessage";

type VendorSpend = { vendor_id: number; vendor_name: string; quotes: number; awarded_value: number; awards: number };
type Month = { month: string; quotes: number; value: number };
type Saving = {
  rfq_id: number;
  rfq_number: string;
  title: string;
  vendor_name: string;
  quote_count: number;
  target_value: number;
  lowest_quote: number;
  average_quote: number;
  highest_quote: number;
  awarded_amount: number;
  saved_vs_average: number;
};

const load = async () => {
  const [summary, vendors, months, savings] = await Promise.all([
    api.analyticsSummary(),
    api.spendByVendor(),
    api.monthly(),
    api.savings(),
  ]);
  return { summary, vendors: vendors as VendorSpend[], months: months as Month[], savings: savings as Saving[] };
};

const lakh = (n: number) => `Rs. ${(n / 100000).toFixed(2)} L`;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export default function AnalyticsPage() {
  const { data, error, loading, reload } = useApi(load);
  const [msg, setMsg] = useState("");

  async function download(path: string, name: string) {
    try {
      await downloadFile(path, name);
    } catch (err) {
      setMsg((err as Error).message);
    }
  }

  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;
  if (!data) return null;
  const { summary, vendors, months, savings } = data;
  const maxSpend = Math.max(1, ...vendors.map((v) => v.awarded_value));
  const maxMonth = Math.max(1, ...months.map((m) => m.value));

  const cards = [
    { label: "Awarded spend", value: formatRupees(summary.awarded_spend), note: `${summary.awarded_rfqs} RFQs awarded` },
    {
      label: "Saved vs average quote",
      value: formatRupees(summary.savings_vs_average),
      note: `${summary.savings_pct}% below what an average quote would cost`,
    },
    { label: "Quotes compared", value: summary.quotes, note: `${lakh(summary.quoted_value)} total quoted` },
    { label: "Read by AI", value: `${Math.round(summary.ai_import_share * 100)}%`, note: "of quotes imported from PDFs" },
  ];

  return (
    <div className="min-h-screen bg-slate-50 p-6 text-slate-800">
      <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="mb-1 text-2xl font-bold text-slate-900">Spend Analytics</h1>
          <p className="text-sm text-slate-500">What the quotation engine has saved, and where the money goes.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {[
            ["/reports/quotes.csv", "quotes.csv", "Quotes CSV"],
            ["/reports/savings.csv", "savings.csv", "Savings CSV"],
            ["/reports/vendor-performance.csv", "vendor_performance.csv", "Vendor performance CSV"],
          ].map(([path, file, label]) => (
            <button key={path} onClick={() => download(path, file)} className="rounded-lg bg-white px-3 py-2 text-sm font-semibold text-slate-700 ring-1 ring-slate-300 hover:bg-slate-100">
              ⬇ {label}
            </button>
          ))}
        </div>
      </div>
      {msg && <p className="mb-3 text-sm text-red-600">{msg}</p>}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((c) => (
          <div key={c.label} className="rounded-xl border border-emerald-200 bg-white p-5 shadow-sm">
            <p className="text-sm font-semibold text-emerald-800">{c.label}</p>
            <p className="mt-2 text-2xl font-bold">{c.value}</p>
            <p className="mt-1 text-xs text-slate-500">{c.note}</p>
          </div>
        ))}
      </div>

      <div className="mt-6 grid grid-cols-1 gap-5 xl:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 font-bold">Awarded spend by vendor</h2>
          <div className="space-y-2.5">
            {vendors.map((v) => (
              <div key={v.vendor_id} className="grid grid-cols-[170px_1fr_110px] items-center gap-3 text-sm">
                <span className="truncate">{v.vendor_name}</span>
                <div className="h-4 rounded bg-slate-100">
                  <div className="h-4 rounded bg-indigo-500" style={{ width: `${(v.awarded_value / maxSpend) * 100}%` }} />
                </div>
                <span className="text-right text-xs text-slate-600">
                  {v.awarded_value ? formatRupees(v.awarded_value) : `${v.quotes} ${v.quotes === 1 ? "quote" : "quotes"}, no award`}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 font-bold">Quotations received per month</h2>
          <div className="flex h-56 items-end gap-4 border-b border-slate-200 px-2">
            {months.map((m) => (
              <div key={m.month} className="flex flex-1 flex-col items-center justify-end gap-1">
                <span className="text-xs font-semibold text-slate-600">{m.quotes}</span>
                <div className="w-full max-w-[70px] rounded-t bg-teal-500" style={{ height: `${(m.value / maxMonth) * 170}px` }} title={formatRupees(m.value)} />
              </div>
            ))}
          </div>
          <div className="flex gap-4 px-2 pt-1">
            {months.map((m) => (
              <div key={m.month} className="flex-1 text-center text-xs text-slate-500">
                {MONTHS[Number(m.month.slice(5)) - 1]} {m.month.slice(2, 4)}
                <br />
                {lakh(m.value)}
              </div>
            ))}
          </div>
        </div>
      </div>

      <h2 className="mb-2 mt-6 text-lg font-bold">Savings per awarded RFQ</h2>
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-slate-100 text-slate-700">
            <tr>
              <th className="px-4 py-3">RFQ</th><th className="px-4 py-3">Awarded to</th><th className="px-4 py-3">Quotes</th>
              <th className="px-4 py-3">Lowest</th><th className="px-4 py-3">Average</th><th className="px-4 py-3">Highest</th>
              <th className="px-4 py-3">Awarded</th><th className="px-4 py-3">Saved vs average</th>
            </tr>
          </thead>
          <tbody>
            {savings.map((s) => (
              <tr key={s.rfq_id} className="border-t border-slate-200">
                <td className="px-4 py-2.5"><span className="font-mono text-xs">{s.rfq_number}</span><br />{s.title}</td>
                <td className="px-4 py-2.5 font-semibold">{s.vendor_name}</td>
                <td className="px-4 py-2.5">{s.quote_count}</td>
                <td className="px-4 py-2.5">{formatRupees(s.lowest_quote)}</td>
                <td className="px-4 py-2.5">{formatRupees(s.average_quote)}</td>
                <td className="px-4 py-2.5">{formatRupees(s.highest_quote)}</td>
                <td className="px-4 py-2.5 font-semibold">{formatRupees(s.awarded_amount)}</td>
                <td className={`px-4 py-2.5 font-bold ${s.saved_vs_average >= 0 ? "text-emerald-700" : "text-amber-700"}`}>
                  {s.saved_vs_average >= 0 ? formatRupees(s.saved_vs_average) : `−${formatRupees(-s.saved_vs_average)} (paid for reliability)`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

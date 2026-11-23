"use client";

import { useState } from "react";
import { api } from "../../src/lib/api";
import { useApi } from "../../src/lib/useApi";
import { formatRupees } from "../../src/lib/formatters";
import { ErrorBox, Loading } from "../../components/StatusMessage";

type RankedQuote = {
  rank: number;
  id: number;
  vendor_name: string;
  quote_number: string;
  total_amount: number | null;
  payment_terms: string | null;
  credit_days: number | null;
  lead_time_days: number | null;
  validity_days: number | null;
  total_score: number;
  effective_cost: number | null;
  warnings: string[];
};

const loadRanking = () => api.rankedQuotes();

function scoreColour(score: number) {
  if (score >= 70) return "bg-emerald-100 text-emerald-800";
  if (score >= 50) return "bg-amber-100 text-amber-800";
  return "bg-rose-100 text-rose-800";
}

export default function RankingsPage() {
  const { data, error, loading, reload } = useApi(loadRanking);
  const [order, setOrder] = useState<"score" | "price">("score");

  if (loading && !data) return <Loading label="Scoring quotations..." />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;

  const results: RankedQuote[] = data?.results || [];
  const weights: Record<string, number> = data?.weights || {};
  const rows =
    order === "score"
      ? results
      : [...results].sort((a, b) => (a.total_amount ?? Infinity) - (b.total_amount ?? Infinity));

  return (
    <div className="min-h-screen bg-slate-50 p-6 text-slate-800">
      <h1 className="mb-1 text-2xl font-bold text-slate-900">Vendor Rankings</h1>
      <p className="mb-6 text-sm text-slate-500">
        Every quotation is scored 0–100 on price, lead time, payment terms and validity by the Python
        ranking engine (<code className="rounded bg-slate-200 px-1">GET /rankings/quotes</code>).
      </p>

      <div className="mb-6 flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <span className="text-sm font-semibold text-slate-700">Order by:</span>
        {(
          [
            ["score", "Ranking score (algorithm)"],
            ["price", "Lowest price only"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            onClick={() => setOrder(key)}
            className={`rounded-lg px-4 py-2 text-sm font-semibold ${
              order === key ? "bg-indigo-700 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"
            }`}
          >
            {label}
          </button>
        ))}
        <span className="ml-auto text-xs text-slate-500">
          Weights:{" "}
          {Object.entries(weights)
            .map(([k, v]) => `${k.replace("_", " ")} ${Math.round(v * 100)}%`)
            .join(" · ")}
        </span>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-slate-100 text-slate-700">
            <tr>
              <th className="px-4 py-3">Rank</th>
              <th className="px-4 py-3">Vendor</th>
              <th className="px-4 py-3">Quote</th>
              <th className="px-4 py-3">Total Amount</th>
              <th className="px-4 py-3">Lead Time</th>
              <th className="px-4 py-3">Payment Terms</th>
              <th className="px-4 py-3">Validity</th>
              <th className="px-4 py-3">Effective Cost</th>
              <th className="px-4 py-3">Score</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className={`border-t border-slate-200 ${r.rank === 1 ? "bg-indigo-50" : ""}`}>
                <td className="px-4 py-3 font-bold text-indigo-700">#{r.rank}</td>
                <td className="px-4 py-3 font-semibold">
                  {r.vendor_name}
                  {r.rank === 1 && (
                    <span className="ml-2 rounded-full bg-indigo-600 px-2 py-0.5 text-xs text-white">Best</span>
                  )}
                </td>
                <td className="px-4 py-3 text-indigo-700">{r.quote_number}</td>
                <td className="whitespace-nowrap px-4 py-3">{r.total_amount == null ? "-" : formatRupees(r.total_amount)}</td>
                <td className="px-4 py-3">{r.lead_time_days ?? "-"} days</td>
                <td className="px-4 py-3">
                  {r.payment_terms ?? "-"}
                  <span className="ml-1 text-xs text-slate-400">({r.credit_days ?? "?"} credit days)</span>
                </td>
                <td className="px-4 py-3">{r.validity_days ?? "-"} days</td>
                <td className="whitespace-nowrap px-4 py-3 text-slate-600">
                  {r.effective_cost == null ? "-" : formatRupees(Math.round(r.effective_cost))}
                </td>
                <td className="px-4 py-3">
                  <span className={`rounded-full px-2.5 py-1 text-xs font-bold ${scoreColour(r.total_score)}`}>
                    {r.total_score.toFixed(1)}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-3 text-xs text-slate-500">
        Effective cost = price × (1 − 12% × credit days ÷ 365): paying later is worth money, paying in advance costs money.
      </p>
    </div>
  );
}

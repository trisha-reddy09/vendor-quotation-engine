"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useState, type FormEvent } from "react";
import { api } from "../../../src/lib/api";
import { useApi } from "../../../src/lib/useApi";
import { formatDate, formatRupees } from "../../../src/lib/formatters";
import { ErrorBox, Loading } from "../../../components/StatusMessage";
import { can, useUser } from "../../../src/lib/auth";

const STATUS_STYLE: Record<string, string> = {
  draft: "bg-slate-100 text-slate-700",
  open: "bg-blue-100 text-blue-800",
  closed: "bg-amber-100 text-amber-800",
  awarded: "bg-emerald-100 text-emerald-800",
  cancelled: "bg-rose-100 text-rose-800",
};

type Ranked = {
  rank: number;
  id: number;
  vendor_id: number;
  vendor_name: string;
  quote_number: string;
  total_amount: number;
  lead_time_days: number | null;
  payment_terms: string | null;
  reliability_index: number | null;
  total_score: number;
  warnings: string[];
};

const EMPTY_QUOTE = { vendor_id: "", quote_number: "", total_amount: "", payment_terms: "", lead_time_days: "", validity_days: "" };

export default function RFQDetailPage() {
  const { id } = useParams<{ id: string }>();
  const loader = useCallback(async () => {
    const [rfq, ranking] = await Promise.all([api.rfq(id), api.rfqRanking(id)]);
    return { rfq, ranking };
  }, [id]);
  const { data, error, loading, reload } = useApi(loader);
  const [quote, setQuote] = useState(EMPTY_QUOTE);
  const [msg, setMsg] = useState("");
  const user = useUser();

  async function addQuote(e: FormEvent) {
    e.preventDefault();
    setMsg("");
    try {
      await api.addRfqQuote(id, {
        vendor_id: Number(quote.vendor_id),
        quote_number: quote.quote_number,
        total_amount: Number(quote.total_amount),
        payment_terms: quote.payment_terms || null,
        lead_time_days: quote.lead_time_days ? Number(quote.lead_time_days) : null,
        validity_days: quote.validity_days ? Number(quote.validity_days) : null,
      });
      setQuote(EMPTY_QUOTE);
      reload();
    } catch (err) {
      setMsg((err as Error).message);
    }
  }

  async function award(r: Ranked) {
    if (!window.confirm(`Award ${data?.rfq.rfq_number} to ${r.vendor_name} (${formatRupees(r.total_amount)})?`)) return;
    try {
      await api.awardRfq(id, r.id);
      reload();
    } catch (err) {
      setMsg((err as Error).message);
    }
  }

  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;
  if (!data) return null;
  const { rfq, ranking } = data;
  const results: Ranked[] = ranking.results;
  const pending = rfq.invited.filter((v: { has_quoted: boolean }) => !v.has_quoted);
  const input = "rounded border border-slate-300 px-2 py-1.5 text-sm";

  return (
    <div className="min-h-screen bg-slate-50 p-6 text-slate-800">
      <Link href="/rfqs" className="text-sm text-indigo-700 hover:underline">&larr; All RFQs</Link>
      <div className="mt-2 flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-bold text-slate-900">{rfq.title}</h1>
        <span className={`rounded-full px-2.5 py-1 text-xs font-semibold capitalize ${STATUS_STYLE[rfq.status]}`}>{rfq.status}</span>
      </div>
      <p className="mb-5 text-sm text-slate-500">
        <span className="font-mono">{rfq.rfq_number}</span> · due {formatDate(rfq.due_date)} · {rfq.description}
      </p>

      <div className="mb-6 grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
          <h2 className="mb-3 font-bold">Line items</h2>
          <table className="min-w-full text-left text-sm">
            <thead className="text-slate-500">
              <tr><th className="py-1">Item</th><th>Qty</th><th>Target unit price</th><th>Line target</th></tr>
            </thead>
            <tbody>
              {rfq.items.map((i: { id: number; description: string; quantity: number; unit: string; target_price: number; line_target: number }) => (
                <tr key={i.id} className="border-t border-slate-100">
                  <td className="py-1.5">{i.description}</td>
                  <td>{i.quantity} {i.unit}</td>
                  <td>{i.target_price ? formatRupees(Number(i.target_price)) : "-"}</td>
                  <td>{i.line_target ? formatRupees(Number(i.line_target)) : "-"}</td>
                </tr>
              ))}
              <tr className="border-t border-slate-300 font-semibold">
                <td className="py-1.5" colSpan={3}>Target value</td>
                <td>{formatRupees(Number(rfq.target_value))}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 font-bold">Invited vendors</h2>
          <ul className="space-y-1.5 text-sm">
            {rfq.invited.map((v: { vendor_id: number; vendor_name: string; has_quoted: boolean }) => (
              <li key={v.vendor_id} className="flex justify-between">
                <span>{v.vendor_name}</span>
                <span className={v.has_quoted ? "text-emerald-700" : "text-slate-400"}>{v.has_quoted ? "✓ quoted" : "awaiting"}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      <h2 className="mb-2 text-lg font-bold">Ranked quotations for this RFQ</h2>
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-slate-100 text-slate-700">
            <tr>
              <th className="px-4 py-3">Rank</th><th className="px-4 py-3">Vendor</th><th className="px-4 py-3">Quote</th>
              <th className="px-4 py-3">Amount</th><th className="px-4 py-3">vs target</th><th className="px-4 py-3">Lead</th>
              <th className="px-4 py-3">Terms</th><th className="px-4 py-3">Reliability</th><th className="px-4 py-3">Score</th><th className="px-4 py-3"></th>
            </tr>
          </thead>
          <tbody>
            {results.map((r) => {
              const diff = rfq.target_value ? (r.total_amount / Number(rfq.target_value) - 1) * 100 : 0;
              const isAwarded = rfq.awarded_quote_id === r.id;
              return (
                <tr key={r.id} className={`border-t border-slate-200 ${isAwarded ? "bg-emerald-50" : r.rank === 1 ? "bg-indigo-50" : ""}`}>
                  <td className="px-4 py-2.5 font-bold text-indigo-700">#{r.rank}</td>
                  <td className="px-4 py-2.5 font-semibold">{r.vendor_name}</td>
                  <td className="px-4 py-2.5 text-indigo-700">{r.quote_number}</td>
                  <td className="px-4 py-2.5">{formatRupees(r.total_amount)}</td>
                  <td className={`px-4 py-2.5 text-xs font-semibold ${diff > 0 ? "text-rose-700" : "text-emerald-700"}`}>
                    {diff > 0 ? "+" : ""}{diff.toFixed(1)}%
                  </td>
                  <td className="px-4 py-2.5">{r.lead_time_days ?? "-"}d</td>
                  <td className="px-4 py-2.5">{r.payment_terms ?? "-"}</td>
                  <td className="px-4 py-2.5">{r.reliability_index?.toFixed(0) ?? "new"}</td>
                  <td className="px-4 py-2.5 font-bold">{r.total_score.toFixed(1)}</td>
                  <td className="px-4 py-2.5 text-right">
                    {isAwarded ? (
                      <span className="rounded-full bg-emerald-600 px-2.5 py-1 text-xs font-semibold text-white">Awarded</span>
                    ) : (rfq.status === "open" || rfq.status === "closed") && can(user, "approve") ? (
                      <button onClick={() => award(r)} className="rounded bg-slate-800 px-2.5 py-1 text-xs font-semibold text-white hover:bg-slate-900">
                        Award
                      </button>
                    ) : null}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {results.length === 0 && <p className="p-6 text-center text-slate-500">No quotes received yet.</p>}
      </div>

      {rfq.status === "open" && can(user, "write") && (
        <form onSubmit={addQuote} className="mt-4 grid grid-cols-2 gap-2 rounded-xl border border-indigo-200 bg-white p-4 shadow-sm md:grid-cols-7">
          <select required value={quote.vendor_id} onChange={(e) => setQuote({ ...quote, vendor_id: e.target.value })} className={input}>
            <option value="">Vendor...</option>
            {rfq.invited.map((v: { vendor_id: number; vendor_name: string }) => (
              <option key={v.vendor_id} value={v.vendor_id}>{v.vendor_name}</option>
            ))}
          </select>
          <input required placeholder="Quote no." value={quote.quote_number} onChange={(e) => setQuote({ ...quote, quote_number: e.target.value })} className={input} />
          <input required type="number" placeholder="Total (Rs.)" value={quote.total_amount} onChange={(e) => setQuote({ ...quote, total_amount: e.target.value })} className={input} />
          <input placeholder="Terms e.g. Net 45" value={quote.payment_terms} onChange={(e) => setQuote({ ...quote, payment_terms: e.target.value })} className={input} />
          <input type="number" placeholder="Lead days" value={quote.lead_time_days} onChange={(e) => setQuote({ ...quote, lead_time_days: e.target.value })} className={input} />
          <input type="number" placeholder="Valid days" value={quote.validity_days} onChange={(e) => setQuote({ ...quote, validity_days: e.target.value })} className={input} />
          <button className="rounded bg-indigo-700 px-3 py-1.5 text-sm font-semibold text-white hover:bg-indigo-800">Add quote</button>
          {pending.length > 0 && (
            <p className="col-span-full text-xs text-slate-500">
              Still awaiting: {pending.map((v: { vendor_name: string }) => v.vendor_name).join(", ")}
            </p>
          )}
        </form>
      )}
      {msg && <p className="mt-2 text-sm text-red-600">{msg}</p>}
    </div>
  );
}

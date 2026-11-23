"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useState, type FormEvent } from "react";
import { api } from "../../../src/lib/api";
import { useApi } from "../../../src/lib/useApi";
import { formatDate, formatRupees } from "../../../src/lib/formatters";
import { ErrorBox, Loading } from "../../../components/StatusMessage";
import { can, useUser } from "../../../src/lib/auth";

type Delivery = {
  id: number;
  po_number: string;
  order_date: string;
  promised_date: string;
  delivered_date: string | null;
  units_ordered: number;
  units_defective: number;
  days_late: number | null;
  status: "on_time" | "late" | "open";
  notes: string | null;
};

const STATUS_STYLE = {
  on_time: "bg-emerald-100 text-emerald-800",
  late: "bg-rose-100 text-rose-800",
  open: "bg-slate-100 text-slate-600",
};

const EMPTY = {
  po_number: "",
  order_date: "",
  promised_date: "",
  delivered_date: "",
  units_ordered: "",
  units_defective: "0",
  notes: "",
};

export default function VendorDetailPage() {
  const { id } = useParams<{ id: string }>();

  // Everything shown on this page, loaded in parallel.
  const loader = useCallback(async () => {
    const [vendor, perf, deliveries, quotes] = await Promise.all([
      api.vendor(id),
      api.vendorPerformance(id),
      api.vendorDeliveries(id),
      api.vendorQuotes(id),
    ]);
    return { vendor, perf, deliveries, quotes };
  }, [id]);
  const { data, error, loading, reload } = useApi(loader);

  const [form, setForm] = useState(EMPTY);
  const [formError, setFormError] = useState("");
  const user = useUser();

  async function addDelivery(e: FormEvent) {
    e.preventDefault();
    setFormError("");
    try {
      await api.addDelivery(id, {
        ...form,
        delivered_date: form.delivered_date || null,
        notes: form.notes || null,
        units_ordered: Number(form.units_ordered),
        units_defective: Number(form.units_defective || 0),
      });
      setForm(EMPTY);
      reload();
    } catch (err) {
      setFormError((err as Error).message);
    }
  }

  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;
  if (!data) return null;

  const { vendor, perf } = data;
  const deliveries: Delivery[] = data.deliveries;
  const pct = (x: number | null, d = 0) => (x == null ? "-" : `${(x * 100).toFixed(d)}%`);

  const kpis = [
    { label: "Reliability index", value: perf.reliability_index == null ? "No history" : perf.reliability_index.toFixed(1), note: "Used by the ranking engine" },
    { label: "On-time delivery", value: pct(perf.on_time_rate), note: `${perf.deliveries} completed deliveries` },
    { label: "Average delay", value: perf.avg_delay_days == null ? "-" : `${perf.avg_delay_days.toFixed(1)} days`, note: "Days past the promised date" },
    { label: "Defect rate", value: pct(perf.defect_rate, 1), note: "Defective ÷ ordered units" },
  ];

  return (
    <div className="min-h-screen bg-slate-50 p-6 text-slate-800">
      <Link href="/vendors" className="text-sm text-indigo-700 hover:underline">
        &larr; All vendors
      </Link>
      <h1 className="mt-2 text-2xl font-bold text-slate-900">{vendor.vendor_name}</h1>
      <p className="mb-6 text-sm text-slate-500">
        {vendor.address || "-"} · {vendor.contact_email || "no email"} · GST {vendor.gst_number || "-"}
      </p>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {kpis.map((k) => (
          <div key={k.label} className="rounded-xl border border-sky-200 bg-white p-5 shadow-sm">
            <p className="text-sm font-semibold text-sky-800">{k.label}</p>
            <p className="mt-2 text-2xl font-bold">{k.value}</p>
            <p className="mt-1 text-xs text-slate-500">{k.note}</p>
          </div>
        ))}
      </div>

      <h2 className="mb-3 mt-8 text-lg font-bold">Delivery history</h2>
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-slate-100 text-slate-700">
            <tr>
              <th className="px-4 py-3">PO</th>
              <th className="px-4 py-3">Ordered</th>
              <th className="px-4 py-3">Promised</th>
              <th className="px-4 py-3">Delivered</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Units</th>
              <th className="px-4 py-3">Defective</th>
              <th className="px-4 py-3">Notes</th>
            </tr>
          </thead>
          <tbody>
            {deliveries.map((d) => (
              <tr key={d.id} className="border-t border-slate-200">
                <td className="px-4 py-2.5 font-medium text-indigo-700">{d.po_number}</td>
                <td className="px-4 py-2.5">{formatDate(d.order_date)}</td>
                <td className="px-4 py-2.5">{formatDate(d.promised_date)}</td>
                <td className="px-4 py-2.5">{formatDate(d.delivered_date)}</td>
                <td className="px-4 py-2.5">
                  <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${STATUS_STYLE[d.status]}`}>
                    {d.status === "late" ? `${d.days_late} days late` : d.status.replace("_", " ")}
                  </span>
                </td>
                <td className="px-4 py-2.5">{d.units_ordered}</td>
                <td className={`px-4 py-2.5 ${d.units_defective ? "font-semibold text-rose-700" : ""}`}>{d.units_defective}</td>
                <td className="px-4 py-2.5 text-slate-500">{d.notes || ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {deliveries.length === 0 && <p className="p-6 text-center text-slate-500">No deliveries recorded yet.</p>}
      </div>

      {can(user, "write") && <form
        onSubmit={addDelivery}
        className="mt-4 grid grid-cols-2 gap-3 rounded-xl border border-indigo-200 bg-white p-4 shadow-sm md:grid-cols-4 xl:grid-cols-8"
      >
        <input required placeholder="PO number" value={form.po_number} onChange={(e) => setForm({ ...form, po_number: e.target.value })} className="rounded border px-2 py-1.5 text-sm" />
        {(["order_date", "promised_date", "delivered_date"] as const).map((k) => (
          <label key={k} className="text-[11px] text-slate-500">
            {k.replace("_", " ")}
            <input type="date" required={k !== "delivered_date"} value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} className="block w-full rounded border px-2 py-1 text-sm text-slate-800" />
          </label>
        ))}
        <input required type="number" min={1} placeholder="Units" value={form.units_ordered} onChange={(e) => setForm({ ...form, units_ordered: e.target.value })} className="rounded border px-2 py-1.5 text-sm" />
        <input type="number" min={0} placeholder="Defective" value={form.units_defective} onChange={(e) => setForm({ ...form, units_defective: e.target.value })} className="rounded border px-2 py-1.5 text-sm" />
        <input placeholder="Notes" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} className="rounded border px-2 py-1.5 text-sm" />
        <button className="rounded bg-indigo-700 px-3 py-1.5 text-sm font-semibold text-white hover:bg-indigo-800">Add delivery</button>
        {formError && <p className="col-span-full text-sm text-red-600">{formError}</p>}
      </form>}

      <h2 className="mb-3 mt-8 text-lg font-bold">Quotations from this vendor</h2>
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-slate-100 text-slate-700">
            <tr>
              <th className="px-4 py-3">Quote</th>
              <th className="px-4 py-3">Date</th>
              <th className="px-4 py-3">Amount</th>
              <th className="px-4 py-3">Payment terms</th>
              <th className="px-4 py-3">Lead time</th>
            </tr>
          </thead>
          <tbody>
            {data.quotes.map((q: { id: number; quote_number: string; quote_date: string; total_amount: number; payment_terms: string; lead_time_days: number }) => (
              <tr key={q.id} className="border-t border-slate-200">
                <td className="px-4 py-2.5 text-indigo-700">{q.quote_number}</td>
                <td className="px-4 py-2.5">{formatDate(q.quote_date)}</td>
                <td className="px-4 py-2.5">{formatRupees(q.total_amount)}</td>
                <td className="px-4 py-2.5">{q.payment_terms}</td>
                <td className="px-4 py-2.5">{q.lead_time_days} days</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

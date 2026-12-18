"use client";

import { useState } from "react";
import { api } from "../../src/lib/api";
import { useApi } from "../../src/lib/useApi";
import { can, useUser } from "../../src/lib/auth";
import { formatRupees } from "../../src/lib/formatters";
import { ErrorBox, Loading } from "../../components/StatusMessage";

type Awarded = { rfq_id: number; rfq_number: string; title: string; vendor_name: string; awarded_amount: number };
type Export = {
  id: number;
  po_number: string;
  status: "ready" | "delivered" | "failed";
  delivery_note: string;
  exported_at: string;
  rfq_number: string;
  supplier: string;
  total_amount_inr: number;
  exported_by: string | null;
  payload: object;
};

const load = async () => {
  const [awarded, exports] = await Promise.all([api.savings(), api.erpExports()]);
  return { awarded: awarded as Awarded[], exports: exports as Export[] };
};

const STATUS = { ready: "bg-amber-100 text-amber-800", delivered: "bg-emerald-100 text-emerald-800", failed: "bg-rose-100 text-rose-800" };

export default function ERPPage() {
  const user = useUser();
  const { data, error, loading, reload } = useApi(load);
  const [preview, setPreview] = useState<{ rfq: string; po: object } | null>(null);
  const [msg, setMsg] = useState("");

  async function show(a: Awarded) {
    setMsg("");
    try {
      setPreview({ rfq: a.rfq_number, po: await api.erpPreview(a.rfq_id) });
    } catch (err) {
      setMsg((err as Error).message);
    }
  }

  async function send(a: Awarded) {
    setMsg("");
    try {
      const res = await api.erpExport(a.rfq_id);
      setPreview({ rfq: a.rfq_number, po: res.payload });
      setMsg(`${res.po_number} handed off to the ERP (${res.status}).`);
      reload();
    } catch (err) {
      setMsg((err as Error).message);
    }
  }

  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;
  if (!data) return null;
  const sent = new Map(data.exports.map((e) => [e.rfq_number, e]));

  return (
    <div className="min-h-screen bg-slate-50 p-6 text-slate-800">
      <h1 className="mb-1 text-2xl font-bold text-slate-900">ERP Hand-off</h1>
      <p className="mb-5 text-sm text-slate-500">
        Awarded RFQs become purchase orders for the main ERP (schema <code className="rounded bg-slate-200 px-1">vqe.purchase_order.v1</code>).
      </p>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-5">
        <div className="xl:col-span-3">
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full text-left text-sm">
              <thead className="bg-slate-100 text-slate-700">
                <tr><th className="px-4 py-3">RFQ</th><th className="px-4 py-3">Supplier</th><th className="px-4 py-3">Amount</th><th className="px-4 py-3">ERP status</th><th className="px-4 py-3"></th></tr>
              </thead>
              <tbody>
                {data.awarded.map((a) => {
                  const e = sent.get(a.rfq_number);
                  return (
                    <tr key={a.rfq_id} className="border-t border-slate-200">
                      <td className="px-4 py-2.5"><span className="font-mono text-xs">{a.rfq_number}</span><br />{a.title}</td>
                      <td className="px-4 py-2.5 font-semibold">{a.vendor_name}</td>
                      <td className="px-4 py-2.5">{formatRupees(a.awarded_amount)}</td>
                      <td className="px-4 py-2.5">
                        {e ? (
                          <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${STATUS[e.status]}`}>
                            {e.po_number} · {e.status}
                          </span>
                        ) : (
                          <span className="text-xs text-slate-400">not sent</span>
                        )}
                      </td>
                      <td className="space-x-2 whitespace-nowrap px-4 py-2.5 text-right">
                        <button onClick={() => show(a)} className="rounded bg-slate-100 px-2.5 py-1 text-xs font-semibold hover:bg-slate-200">Preview PO</button>
                        {!e && can(user, "write") && (
                          <button onClick={() => send(a)} className="rounded bg-indigo-700 px-2.5 py-1 text-xs font-semibold text-white hover:bg-indigo-800">Send to ERP</button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            {data.awarded.length === 0 && <p className="p-6 text-center text-slate-500">No awarded RFQs yet.</p>}
          </div>
          {msg && <p className="mt-3 rounded-lg bg-indigo-50 p-3 text-sm text-indigo-900">{msg}</p>}

          <h2 className="mb-2 mt-6 font-bold">Hand-off log</h2>
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full text-left text-sm">
              <thead className="bg-slate-100 text-slate-700">
                <tr><th className="px-4 py-2.5">PO</th><th className="px-4 py-2.5">Supplier</th><th className="px-4 py-2.5">Amount</th><th className="px-4 py-2.5">Sent by</th><th className="px-4 py-2.5">When</th><th className="px-4 py-2.5">Note</th></tr>
              </thead>
              <tbody>
                {data.exports.map((e) => (
                  <tr key={e.id} className="border-t border-slate-200">
                    <td className="px-4 py-2 font-mono text-xs">{e.po_number}</td>
                    <td className="px-4 py-2">{e.supplier}</td>
                    <td className="px-4 py-2">{formatRupees(Number(e.total_amount_inr))}</td>
                    <td className="px-4 py-2">{e.exported_by}</td>
                    <td className="px-4 py-2 text-xs">{new Date(e.exported_at).toLocaleString("en-IN")}</td>
                    <td className="px-4 py-2 text-xs text-slate-500">{e.delivery_note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm xl:col-span-2">
          <h2 className="mb-2 font-bold">Purchase order payload {preview && <span className="font-mono text-xs text-slate-500">({preview.rfq})</span>}</h2>
          {preview ? (
            <pre className="max-h-[640px] overflow-auto rounded bg-slate-900 p-3 font-mono text-[11px] leading-relaxed text-emerald-200">
              {JSON.stringify(preview.po, null, 2)}
            </pre>
          ) : (
            <p className="text-sm text-slate-500">Choose &quot;Preview PO&quot; to see exactly what the ERP receives.</p>
          )}
        </div>
      </div>
    </div>
  );
}

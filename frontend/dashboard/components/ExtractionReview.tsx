"use client";

import Link from "next/link";
import { useState } from "react";
import { api } from "../src/lib/api";
import { formatRupees } from "../src/lib/formatters";

type Mapping = {
  vendor: { id: number; vendor_name: string } | null;
  vendor_matched_by: string | null;
  will_create_vendor: boolean;
  rfq: { id: number; rfq_number: string; title: string; status: string } | null;
  rfq_open: boolean;
  vendor_invited: boolean;
  duplicate_quote: boolean;
  already_imported: { id: number; quote_id: number } | null;
};

type Saved = {
  vendor: { id: number; vendor_name: string };
  rfq: { id: number; rfq_number: string } | null;
  quote: { quote_number: string; total_amount: number };
  corrected_fields: string[];
  actions: string[];
};

const EDITABLE: { key: string; label: string; type?: string }[] = [
  { key: "vendor_name", label: "Vendor name" },
  { key: "vendor_email", label: "Email" },
  { key: "gst_number", label: "GSTIN" },
  { key: "quote_number", label: "Quote number" },
  { key: "quote_date", label: "Quote date", type: "date" },
  { key: "rfq_reference", label: "RFQ reference" },
  { key: "total_amount", label: "Total amount (Rs.)", type: "number" },
  { key: "payment_terms", label: "Payment terms" },
  { key: "lead_time_days", label: "Lead time (days)", type: "number" },
  { key: "validity_days", label: "Validity (days)", type: "number" },
];

const NUMERIC = ["total_amount", "lead_time_days", "validity_days"];

export default function ExtractionReview({
  extractionId,
  extracted,
  mapping,
  onDone,
}: {
  extractionId: number;
  extracted: Record<string, string | number | null>;
  mapping: Mapping;
  onDone: () => void;
}) {
  const [values, setValues] = useState<Record<string, string>>(
    Object.fromEntries(EDITABLE.map((f) => [f.key, extracted[f.key] == null ? "" : String(extracted[f.key])]))
  );
  const [createVendor, setCreateVendor] = useState(mapping.will_create_vendor);
  const [saved, setSaved] = useState<Saved | null>(null);
  const [error, setError] = useState("");
  const [rejected, setRejected] = useState(false);

  async function save() {
    setError("");
    const body: Record<string, unknown> = { create_vendor: createVendor };
    for (const f of EDITABLE) {
      const v = values[f.key].trim();
      body[f.key] = v === "" ? null : NUMERIC.includes(f.key) ? Number(v) : v;
    }
    try {
      setSaved(await api.saveExtraction(extractionId, body));
      onDone();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function reject() {
    try {
      await api.rejectExtraction(extractionId);
      setRejected(true);
      onDone();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  if (saved) {
    return (
      <div className="mt-4 rounded-xl border-2 border-emerald-300 bg-emerald-50 p-5">
        <p className="text-lg font-bold text-emerald-900">
          ✓ Saved quote {saved.quote.quote_number} ({formatRupees(saved.quote.total_amount)})
        </p>
        <ul className="mt-2 list-disc pl-5 text-sm text-emerald-900">
          {saved.actions.map((a) => (
            <li key={a}>{a}</li>
          ))}
          {saved.corrected_fields.length > 0 && <li>Reviewer corrected: {saved.corrected_fields.join(", ")}</li>}
        </ul>
        <div className="mt-3 flex gap-3 text-sm font-semibold">
          <Link href={`/vendors/${saved.vendor.id}`} className="text-indigo-700 hover:underline">Open vendor &rarr;</Link>
          {saved.rfq && (
            <Link href={`/rfqs/${saved.rfq.id}`} className="text-indigo-700 hover:underline">
              See {saved.rfq.rfq_number} ranking &rarr;
            </Link>
          )}
        </div>
      </div>
    );
  }
  if (rejected) {
    return <p className="mt-4 rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-600">Extraction rejected - nothing was saved.</p>;
  }

  return (
    <div className="mt-4 rounded-xl border-2 border-indigo-200 bg-white p-5 shadow-sm">
      <h2 className="mb-1 text-lg font-bold">Review &amp; save to database</h2>
      <p className="mb-3 text-xs text-slate-500">Correct anything the AI got wrong. Changed fields are recorded in the extraction log.</p>

      <div className="mb-4 grid grid-cols-1 gap-2 text-sm md:grid-cols-3">
        <div className="rounded-lg bg-slate-50 p-3">
          <p className="text-xs font-semibold uppercase text-slate-500">Vendor</p>
          {mapping.vendor ? (
            <p>
              <b>{mapping.vendor.vendor_name}</b> (#{mapping.vendor.id})<br />
              <span className="text-xs text-emerald-700">matched by {mapping.vendor_matched_by?.replace("_", " ")}</span>
            </p>
          ) : (
            <label className="mt-1 flex items-center gap-2">
              <input type="checkbox" checked={createVendor} onChange={(e) => setCreateVendor(e.target.checked)} className="accent-indigo-600" />
              <span>New vendor - create it</span>
            </label>
          )}
        </div>
        <div className="rounded-lg bg-slate-50 p-3">
          <p className="text-xs font-semibold uppercase text-slate-500">RFQ</p>
          {mapping.rfq ? (
            <p>
              <b>{mapping.rfq.rfq_number}</b> · {mapping.rfq.status}<br />
              <span className="text-xs text-slate-500">
                {mapping.vendor_invited ? "vendor was invited" : "vendor will be added to invitations"}
              </span>
            </p>
          ) : (
            <p className="text-slate-500">No RFQ reference - saved as a standalone quote</p>
          )}
        </div>
        <div className={`rounded-lg p-3 ${mapping.duplicate_quote || mapping.already_imported ? "bg-rose-50" : "bg-slate-50"}`}>
          <p className="text-xs font-semibold uppercase text-slate-500">Duplicate check</p>
          {mapping.already_imported ? (
            <p className="text-rose-700">This exact PDF was already imported (extraction #{mapping.already_imported.id}).</p>
          ) : mapping.duplicate_quote ? (
            <p className="text-rose-700">Quote number already exists for this vendor.</p>
          ) : (
            <p className="text-emerald-700">New quote - OK to save</p>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-x-4 gap-y-2 md:grid-cols-5">
        {EDITABLE.map((f) => {
          const changed = values[f.key] !== (extracted[f.key] == null ? "" : String(extracted[f.key]));
          return (
            <label key={f.key} className="text-xs text-slate-500">
              {f.label} {changed && <span className="font-bold text-amber-600">(edited)</span>}
              <input
                type={f.type || "text"}
                value={values[f.key]}
                onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}
                className={`mt-0.5 block w-full rounded border px-2 py-1.5 text-sm text-slate-800 ${changed ? "border-amber-400 bg-amber-50" : "border-slate-300"}`}
              />
            </label>
          );
        })}
      </div>

      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      <div className="mt-4 flex gap-3">
        <button onClick={save} className="rounded-lg bg-emerald-600 px-5 py-2 text-sm font-semibold text-white hover:bg-emerald-700">
          Save to database
        </button>
        <button onClick={reject} className="rounded-lg bg-slate-100 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-200">
          Reject
        </button>
      </div>
    </div>
  );
}

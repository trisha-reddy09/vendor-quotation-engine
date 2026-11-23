"use client";

import { useState, type ChangeEvent } from "react";
import { api } from "../../src/lib/api";
import { useApi } from "../../src/lib/useApi";
import { formatRupees } from "../../src/lib/formatters";
import ExtractionReview from "../../components/ExtractionReview";
import { can, useUser } from "../../src/lib/auth";

type Extraction = {
  extraction_id: number;
  mapping: React.ComponentProps<typeof ExtractionReview>["mapping"];
  source_file: string;
  pages: number;
  method: "hybrid" | "rules";
  model: string | null;
  duration_ms: number;
  text_preview: string;
  raw: Record<string, unknown>;
  field_sources: Record<string, "llm" | "rules">;
  extracted: Record<string, string | number | null>;
  warnings: { field: string; message: string }[];
};

// Cleaned field -> raw field it came from, and how to display it.
const FIELDS: { key: string; raw: string; label: string; show?: (v: unknown) => string }[] = [
  { key: "vendor_name", raw: "vendor_name", label: "Vendor" },
  { key: "vendor_email", raw: "vendor_email", label: "Email" },
  { key: "gst_number", raw: "gst_number", label: "GSTIN" },
  { key: "quote_number", raw: "quote_number", label: "Quote number" },
  { key: "quote_date", raw: "quote_date", label: "Quote date" },
  { key: "rfq_reference", raw: "rfq_reference", label: "RFQ reference" },
  { key: "total_amount", raw: "total_amount", label: "Total amount", show: (v) => (v == null ? "-" : formatRupees(Number(v))) },
  { key: "payment_terms", raw: "payment_terms", label: "Payment terms" },
  { key: "lead_time_days", raw: "lead_time", label: "Lead time", show: (v) => (v == null ? "-" : `${v} days`) },
  { key: "validity_days", raw: "validity", label: "Validity", show: (v) => (v == null ? "-" : `${v} days`) },
];

const loadSetup = async () => {
  const [status, samples] = await Promise.all([api.extractionStatus(), api.extractionSamples()]);
  return { status, samples: samples as string[] };
};

type LogRow = {
  id: number;
  source_file: string;
  method: string;
  duration_ms: number;
  status: "previewed" | "saved" | "rejected";
  vendor_created: boolean;
  corrected_fields: string[];
  warning_count: number;
  vendor_name: string | null;
  vendor_name_extracted: string | null;
  quote_number: string | null;
  rfq_number: string | null;
  created_at: string;
};

const LOG_STYLE = {
  previewed: "bg-slate-100 text-slate-600",
  saved: "bg-emerald-100 text-emerald-800",
  rejected: "bg-rose-100 text-rose-800",
};

export default function ExtractionPage() {
  const setup = useApi(loadSetup);
  const logs = useApi(api.extractionLogs);
  const user = useUser();
  const [useLlm, setUseLlm] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [result, setResult] = useState<Extraction | null>(null);
  const [error, setError] = useState("");

  async function run(label: string, job: () => Promise<Extraction>) {
    setBusy(label);
    setError("");
    setResult(null);
    try {
      setResult(await job());
      logs.reload();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(null);
    }
  }

  function onFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) run(file.name, () => api.extractPdf(file, useLlm));
    e.target.value = "";
  }

  const status = setup.data?.status;
  if (!can(user, "write")) {
    return <p className="p-6 text-sm text-slate-600">AI extraction is available to procurement and admin users only.</p>;
  }

  return (
    <div className="min-h-screen bg-slate-50 p-6 text-slate-800">
      <h1 className="mb-1 text-2xl font-bold text-slate-900">AI PDF Extraction</h1>
      <p className="mb-5 text-sm text-slate-500">
        Upload a vendor quotation PDF. A free local LLM (Ollama via LangChain) reads it together with a rule-based
        extractor, and every value is cleaned and checked against the PDF text.
      </p>

      <div className="mb-5 flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <span
          className={`rounded-full px-3 py-1 text-xs font-bold ${
            status?.ollama === "up" ? "bg-emerald-100 text-emerald-800" : "bg-rose-100 text-rose-800"
          }`}
        >
          Ollama {status?.ollama ?? "..."} · {status?.model ?? ""}
        </span>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={useLlm} onChange={(e) => setUseLlm(e.target.checked)} className="accent-indigo-600" />
          Use local LLM
        </label>
        <span className="mx-1 h-5 w-px bg-slate-300" />
        <label className="cursor-pointer rounded-lg bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800">
          Upload PDF
          <input type="file" accept="application/pdf" onChange={onFile} className="hidden" />
        </label>
        <span className="text-sm text-slate-500">or try a sample:</span>
        {(setup.data?.samples || []).map((name) => (
          <button
            key={name}
            disabled={!!busy}
            onClick={() => run(name, () => api.extractSample(name, useLlm))}
            className="rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-200 disabled:opacity-50"
          >
            {name}
          </button>
        ))}
      </div>

      {busy && (
        <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-6 text-sm text-indigo-800">
          Reading <b>{busy}</b>
          {useLlm ? " with the local LLM - this takes 10-30 seconds on a laptop CPU..." : "..."}
        </div>
      )}
      {error && <div className="rounded-xl border border-red-200 bg-red-50 p-5 text-sm text-red-800">{error}</div>}

      {result && (
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-5">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm xl:col-span-2">
            <h2 className="mb-2 font-bold">
              PDF text <span className="text-xs font-normal text-slate-500">({result.source_file}, {result.pages} page)</span>
            </h2>
            <pre className="max-h-[560px] overflow-auto whitespace-pre-wrap rounded bg-slate-900 p-3 font-mono text-[11px] leading-relaxed text-slate-100">
              {result.text_preview}
            </pre>
          </div>
          <div className="xl:col-span-3">
            <div className="mb-3 flex flex-wrap gap-2 text-xs">
              <span className="rounded-full bg-indigo-100 px-3 py-1 font-semibold text-indigo-800">Method: {result.method}</span>
              {result.model && <span className="rounded-full bg-slate-100 px-3 py-1 font-semibold">Model: {result.model}</span>}
              <span className="rounded-full bg-slate-100 px-3 py-1 font-semibold">{(result.duration_ms / 1000).toFixed(1)} s</span>
            </div>
            <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
              <table className="min-w-full text-left text-sm">
                <thead className="bg-slate-100 text-slate-700">
                  <tr>
                    <th className="px-3 py-2.5">Field</th>
                    <th className="px-3 py-2.5">As written in PDF</th>
                    <th className="px-3 py-2.5">Cleaned value</th>
                    <th className="px-3 py-2.5">Source</th>
                  </tr>
                </thead>
                <tbody>
                  {FIELDS.map((f) => {
                    const value = result.extracted[f.key];
                    const src = result.field_sources[f.raw];
                    return (
                      <tr key={f.key} className="border-t border-slate-200">
                        <td className="px-3 py-2 font-semibold">{f.label}</td>
                        <td className="px-3 py-2 text-slate-500">{String(result.raw[f.raw] ?? "-")}</td>
                        <td className={`px-3 py-2 font-medium ${value == null ? "text-rose-600" : ""}`}>
                          {f.show ? f.show(value) : (value ?? "not found")}
                        </td>
                        <td className="px-3 py-2">
                          {src && (
                            <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${src === "llm" ? "bg-violet-100 text-violet-800" : "bg-sky-100 text-sky-800"}`}>
                              {src === "llm" ? "LLM" : "regex"}
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {result.warnings.length > 0 ? (
              <ul className="mt-3 space-y-1 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
                {result.warnings.map((w, i) => (
                  <li key={i}>⚠ {w.message}</li>
                ))}
              </ul>
            ) : (
              <p className="mt-3 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
                ✓ All required fields found and verified against the PDF text.
              </p>
            )}
            <ExtractionReview
              key={result.extraction_id}
              extractionId={result.extraction_id}
              extracted={result.extracted}
              mapping={result.mapping}
              onDone={logs.reload}
            />
          </div>
        </div>
      )}

      <h2 className="mb-2 mt-8 text-lg font-bold">Extraction log</h2>
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-slate-100 text-slate-700">
            <tr>
              <th className="px-3 py-2.5">#</th>
              <th className="px-3 py-2.5">File</th>
              <th className="px-3 py-2.5">Method</th>
              <th className="px-3 py-2.5">Time</th>
              <th className="px-3 py-2.5">Status</th>
              <th className="px-3 py-2.5">Vendor</th>
              <th className="px-3 py-2.5">Quote / RFQ</th>
              <th className="px-3 py-2.5">Corrected by reviewer</th>
            </tr>
          </thead>
          <tbody>
            {((logs.data || []) as LogRow[]).slice(0, 12).map((l) => (
              <tr key={l.id} className="border-t border-slate-200">
                <td className="px-3 py-2 text-slate-400">{l.id}</td>
                <td className="px-3 py-2">{l.source_file}</td>
                <td className="px-3 py-2">{l.method}</td>
                <td className="px-3 py-2">{(l.duration_ms / 1000).toFixed(1)} s</td>
                <td className="px-3 py-2">
                  <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${LOG_STYLE[l.status]}`}>{l.status}</span>
                </td>
                <td className="px-3 py-2">
                  {l.vendor_name ?? l.vendor_name_extracted ?? "-"}
                  {l.vendor_created && <span className="ml-1 rounded bg-indigo-100 px-1.5 text-xs text-indigo-800">new</span>}
                </td>
                <td className="px-3 py-2">{l.quote_number ? `${l.quote_number}${l.rfq_number ? " / " + l.rfq_number : ""}` : "-"}</td>
                <td className="px-3 py-2 text-xs text-amber-700">{l.corrected_fields.join(", ")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

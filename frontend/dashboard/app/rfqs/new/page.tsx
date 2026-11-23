"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { api } from "../../../src/lib/api";
import { useApi } from "../../../src/lib/useApi";

type Item = { description: string; quantity: string; unit: string; target_price: string };
const EMPTY_ITEM: Item = { description: "", quantity: "1", unit: "nos", target_price: "" };

export default function NewRFQPage() {
  const router = useRouter();
  const vendors = useApi(api.vendors);
  const [form, setForm] = useState({ rfq_number: "", title: "", description: "", due_date: "" });
  const [items, setItems] = useState<Item[]>([{ ...EMPTY_ITEM }]);
  const [invited, setInvited] = useState<number[]>([]);
  const [error, setError] = useState("");

  function setItem(i: number, key: keyof Item, value: string) {
    setItems(items.map((it, j) => (j === i ? { ...it, [key]: value } : it)));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      const rfq = await api.createRfq({
        ...form,
        description: form.description || null,
        due_date: form.due_date || null,
        items: items.map((it) => ({
          description: it.description,
          quantity: Number(it.quantity),
          unit: it.unit || "nos",
          target_price: it.target_price ? Number(it.target_price) : null,
        })),
        vendor_ids: invited,
      });
      router.push(`/rfqs/${rfq.id}`);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  const input = "rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500";

  return (
    <form onSubmit={submit} className="min-h-screen bg-slate-50 p-6 text-slate-800">
      <h1 className="mb-1 text-2xl font-bold text-slate-900">New Request for Quotation</h1>
      <p className="mb-6 text-sm text-slate-500">Describe what you need, then invite vendors to quote.</p>

      <div className="mb-5 grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm md:grid-cols-4">
        <input required placeholder="RFQ number (e.g. RFQ-2026-016)" value={form.rfq_number} onChange={(e) => setForm({ ...form, rfq_number: e.target.value })} className={input} />
        <input required placeholder="Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className={`${input} md:col-span-2`} />
        <input type="date" value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} className={input} />
        <textarea placeholder="Specification / notes" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className={`${input} md:col-span-4`} rows={2} />
      </div>

      <h2 className="mb-2 font-bold">Line items</h2>
      <div className="mb-5 space-y-2 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        {items.map((it, i) => (
          <div key={i} className="grid grid-cols-12 gap-2">
            <input required placeholder="Item description" value={it.description} onChange={(e) => setItem(i, "description", e.target.value)} className={`${input} col-span-6`} />
            <input required type="number" min={1} placeholder="Qty" value={it.quantity} onChange={(e) => setItem(i, "quantity", e.target.value)} className={`${input} col-span-1`} />
            <input placeholder="Unit" value={it.unit} onChange={(e) => setItem(i, "unit", e.target.value)} className={`${input} col-span-1`} />
            <input type="number" min={1} placeholder="Target unit price (Rs.)" value={it.target_price} onChange={(e) => setItem(i, "target_price", e.target.value)} className={`${input} col-span-3`} />
            <button type="button" onClick={() => setItems(items.filter((_, j) => j !== i))} disabled={items.length === 1} className="col-span-1 rounded-lg text-sm text-red-600 hover:bg-red-50 disabled:opacity-30">
              Remove
            </button>
          </div>
        ))}
        <button type="button" onClick={() => setItems([...items, { ...EMPTY_ITEM }])} className="rounded-lg bg-slate-100 px-3 py-1.5 text-sm font-semibold hover:bg-slate-200">
          + Add item
        </button>
      </div>

      <h2 className="mb-2 font-bold">Invite vendors</h2>
      <div className="mb-5 flex flex-wrap gap-2 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        {(vendors.data || []).map((v: { id: number; vendor_name: string }) => {
          const on = invited.includes(v.id);
          return (
            <button
              type="button"
              key={v.id}
              onClick={() => setInvited(on ? invited.filter((x) => x !== v.id) : [...invited, v.id])}
              className={`rounded-full px-3 py-1.5 text-sm font-semibold ${on ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"}`}
            >
              {on ? "✓ " : ""}
              {v.vendor_name}
            </button>
          );
        })}
      </div>

      {error && <p className="mb-3 text-sm text-red-600">{error}</p>}
      <button className="rounded-lg bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700">Create RFQ</button>
    </form>
  );
}

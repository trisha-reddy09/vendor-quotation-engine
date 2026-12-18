"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { api } from "../../src/lib/api";
import { useApi } from "../../src/lib/useApi";
import { ErrorBox, Loading } from "../../components/StatusMessage";
import { can, useUser } from "../../src/lib/auth";

type Vendor = {
  id: number;
  vendor_name: string;
  contact_email: string | null;
  phone: string | null;
  address: string | null;
  gst_number: string | null;
  perf?: Perf;
};

type Perf = { vendor_id: number; on_time_rate: number | null; defect_rate: number | null; reliability_index: number | null };

// Vendors and their delivery KPIs, merged by vendor id.
async function loadVendors() {
  const [vendors, perf] = await Promise.all([api.vendors(), api.performance()]);
  const byId = new Map((perf as Perf[]).map((p) => [p.vendor_id, p]));
  return (vendors as Vendor[]).map((v) => ({ ...v, perf: byId.get(v.id) }));
}

function pct(x: number | null | undefined, digits = 0) {
  return x == null ? "-" : `${(x * 100).toFixed(digits)}%`;
}

const EMPTY_FORM = { vendor_name: "", contact_email: "", phone: "", address: "", gst_number: "" };

export default function VendorsPage() {
  const { data, error, loading, reload } = useApi(loadVendors);
  const vendors: Vendor[] = data || [];
  const canWrite = can(useUser(), "write");

  const [search, setSearch] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  const term = search.trim().toLowerCase();
  const shown = vendors.filter(
    (v) =>
      !term ||
      v.vendor_name.toLowerCase().includes(term) ||
      (v.address || "").toLowerCase().includes(term)
  );

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFormError("");
    // Send null instead of "" so optional fields skip validation.
    const payload = Object.fromEntries(
      Object.entries(form).map(([k, v]) => [k, v.trim() || null])
    );
    try {
      await api.createVendor(payload);
      setForm(EMPTY_FORM);
      setShowForm(false);
      reload();
    } catch (err) {
      setFormError((err as Error).message);
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(vendor: Vendor) {
    if (!window.confirm(`Delete ${vendor.vendor_name} and all of its quotes?`)) return;
    try {
      await api.deleteVendor(vendor.id);
      reload();
    } catch (err) {
      window.alert((err as Error).message);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 p-6 text-slate-800">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="mb-1 text-2xl font-bold text-slate-900">Vendor List</h1>
          <p className="text-sm text-slate-500">
            Live data from PostgreSQL via <code className="rounded bg-slate-200 px-1">GET /vendors</code>.
          </p>
        </div>
        {canWrite && <button
          onClick={() => setShowForm(!showForm)}
          className="rounded-lg bg-indigo-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800"
        >
          {showForm ? "Cancel" : "+ Add Vendor"}
        </button>}
      </div>

      {showForm && (
        <form
          onSubmit={handleCreate}
          className="mb-6 grid grid-cols-1 gap-3 rounded-xl border border-indigo-200 bg-white p-5 shadow-sm sm:grid-cols-2 lg:grid-cols-3"
        >
          {(
            [
              ["vendor_name", "Vendor name *"],
              ["contact_email", "Email"],
              ["phone", "Phone"],
              ["address", "City / address"],
              ["gst_number", "GST number (15 chars)"],
            ] as const
          ).map(([key, label]) => (
            <input
              key={key}
              placeholder={label}
              value={form[key]}
              required={key === "vendor_name"}
              onChange={(e) => setForm({ ...form, [key]: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
            />
          ))}
          <button
            disabled={saving}
            className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
          >
            {saving ? "Saving..." : "Save vendor"}
          </button>
          {formError && <p className="text-sm text-red-600 sm:col-span-3">{formError}</p>}
        </form>
      )}

      <div className="mb-5 flex flex-wrap items-center gap-4">
        <div className="rounded-xl border border-slate-200 bg-white px-5 py-3 shadow-sm">
          <p className="text-xs font-medium uppercase text-slate-500">Registered Vendors</p>
          <p className="text-2xl font-bold text-indigo-700">{vendors.length}</p>
        </div>
        <input
          placeholder="Search by name or city..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="min-w-[260px] flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm outline-none focus:border-indigo-500"
        />
      </div>

      {loading && !data ? (
        <Loading />
      ) : error ? (
        <ErrorBox message={error} onRetry={reload} />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="min-w-full text-left text-sm">
            <thead className="bg-slate-100 text-slate-700">
              <tr>
                <th className="px-4 py-3">ID</th>
                <th className="px-4 py-3">Vendor Name</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Phone</th>
                <th className="px-4 py-3">Address</th>
                <th className="px-4 py-3">GST Number</th>
                <th className="px-4 py-3">On-time</th>
                <th className="px-4 py-3">Defects</th>
                <th className="px-4 py-3">Reliability</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody>
              {shown.map((vendor) => (
                <tr key={vendor.id} className="border-t border-slate-200 hover:bg-indigo-50">
                  <td className="px-4 py-3 text-slate-400">{vendor.id}</td>
                  <td className="px-4 py-3 font-semibold">
                    <Link href={`/vendors/${vendor.id}`} className="text-indigo-700 hover:underline">
                      {vendor.vendor_name}
                    </Link>
                  </td>
                  <td className="px-4 py-3">{vendor.contact_email || "-"}</td>
                  <td className="px-4 py-3">{vendor.phone || "-"}</td>
                  <td className="px-4 py-3">{vendor.address || "-"}</td>
                  <td className="px-4 py-3 font-mono text-xs">{vendor.gst_number || "-"}</td>
                  <td className="px-4 py-3">{pct(vendor.perf?.on_time_rate)}</td>
                  <td className="px-4 py-3">{pct(vendor.perf?.defect_rate, 1)}</td>
                  <td className="px-4 py-3">
                    {vendor.perf?.reliability_index == null ? (
                      <span className="text-xs text-slate-400">no history</span>
                    ) : (
                      <span
                        className={`rounded-full px-2 py-0.5 text-xs font-bold ${
                          vendor.perf.reliability_index >= 75
                            ? "bg-emerald-100 text-emerald-800"
                            : vendor.perf.reliability_index >= 50
                              ? "bg-amber-100 text-amber-800"
                              : "bg-rose-100 text-rose-800"
                        }`}
                      >
                        {vendor.perf.reliability_index.toFixed(0)}
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {canWrite && <button
                      onClick={() => handleDelete(vendor)}
                      className="rounded px-2 py-1 text-xs font-semibold text-red-600 hover:bg-red-50"
                    >
                      Delete
                    </button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {shown.length === 0 && (
            <p className="p-6 text-center text-slate-500">No vendors found.</p>
          )}
        </div>
      )}
    </div>
  );
}

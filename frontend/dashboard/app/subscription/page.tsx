"use client";

import { useState } from "react";
import { api } from "../../src/lib/api";
import { useApi } from "../../src/lib/useApi";
import { can, useUser } from "../../src/lib/auth";
import { formatRupees } from "../../src/lib/formatters";
import { ErrorBox, Loading } from "../../components/StatusMessage";

type Plan = {
  code: string;
  name: string;
  monthly_price_inr: number;
  max_users: number | null;
  features: Record<string, boolean>;
};

const FEATURE_LABELS: Record<string, string> = {
  ranking: "Vendor ranking engine",
  custom_profiles: "Custom ranking profiles",
  ai_extraction: "AI PDF extraction (local LLM)",
  analytics: "Spend analytics & reports",
  erp_export: "ERP hand-off export",
};

const load = async () => {
  const [tenant, plans] = await Promise.all([api.tenant(), api.plans()]);
  return { tenant, plans: plans as Plan[] };
};

export default function SubscriptionPage() {
  const user = useUser();
  const { data, error, loading, reload } = useApi(load);
  const [msg, setMsg] = useState("");

  async function choose(plan: Plan) {
    if (!window.confirm(`Switch to the ${plan.name} plan at ${formatRupees(plan.monthly_price_inr)}/month?`)) return;
    try {
      await api.changePlan(plan.code);
      setMsg(`Now on ${plan.name}. (Payment is confirmed by the ERP's billing gateway.)`);
      reload();
      window.location.reload(); // refresh the sidebar's plan badge and menu
    } catch (err) {
      setMsg((err as Error).message);
    }
  }

  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;
  if (!data) return null;
  const { tenant, plans } = data;
  const usage = tenant.usage;

  return (
    <div className="min-h-screen bg-slate-50 p-6 text-slate-800">
      <h1 className="mb-1 text-2xl font-bold text-slate-900">Subscription</h1>
      <p className="mb-5 text-sm text-slate-500">
        {tenant.name} · your data is isolated from every other subscriber by PostgreSQL row-level security.
      </p>

      <div className="mb-6 grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="rounded-xl border-2 border-indigo-300 bg-white p-5 shadow-sm">
          <p className="text-xs font-bold uppercase text-indigo-700">Current plan</p>
          <p className="mt-1 text-2xl font-bold">{tenant.plan.name}</p>
          <p className="mt-1 text-sm">
            Status: <b className="capitalize">{tenant.status}</b>
            {tenant.status === "trial" && (
              <span className={`ml-2 rounded-full px-2 py-0.5 text-xs font-semibold ${tenant.trial_expired ? "bg-rose-100 text-rose-800" : "bg-amber-100 text-amber-800"}`}>
                {tenant.trial_expired ? "trial ended - read-only" : `${tenant.trial_days_left} days left`}
              </span>
            )}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
          <p className="mb-2 text-xs font-bold uppercase text-slate-500">Usage</p>
          <div className="grid grid-cols-5 gap-3 text-center">
            {[
              ["Users", `${usage.users}${tenant.plan.max_users ? " / " + tenant.plan.max_users : ""}`],
              ["Vendors", usage.vendors],
              ["Quotes", usage.quotes],
              ["RFQs", usage.rfqs],
              ["AI imports", usage.ai_imports],
            ].map(([label, value]) => (
              <div key={label as string}>
                <p className="text-2xl font-bold text-slate-900">{value}</p>
                <p className="text-xs text-slate-500">{label}</p>
              </div>
            ))}
          </div>
          {tenant.plan.max_users && (
            <div className="mt-3 h-2 rounded bg-slate-100">
              <div className="h-2 rounded bg-indigo-500" style={{ width: `${Math.min(100, (usage.users / tenant.plan.max_users) * 100)}%` }} />
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {plans.map((p) => {
          const current = p.code === tenant.plan.code;
          return (
            <div key={p.code} className={`rounded-xl border bg-white p-5 shadow-sm ${current ? "border-indigo-500 ring-2 ring-indigo-200" : "border-slate-200"}`}>
              <p className="text-lg font-bold">{p.name}</p>
              <p className="mt-1 text-3xl font-extrabold">
                {formatRupees(p.monthly_price_inr)}<span className="text-sm font-normal text-slate-500"> /month</span>
              </p>
              <p className="mt-1 text-sm text-slate-500">{p.max_users ? `Up to ${p.max_users} users` : "Unlimited users"}</p>
              <ul className="mt-3 space-y-1 text-sm">
                {Object.entries(FEATURE_LABELS).map(([key, label]) => (
                  <li key={key} className={p.features[key] ? "" : "text-slate-400 line-through"}>
                    {p.features[key] ? "✓" : "✕"} {label}
                  </li>
                ))}
              </ul>
              {current ? (
                <p className="mt-4 rounded-lg bg-indigo-50 py-2 text-center text-sm font-semibold text-indigo-700">Current plan</p>
              ) : can(user, "manageUsers") ? (
                <button onClick={() => choose(p)} className="mt-4 w-full rounded-lg bg-indigo-700 py-2 text-sm font-semibold text-white hover:bg-indigo-800">
                  Switch to {p.name}
                </button>
              ) : (
                <p className="mt-4 text-center text-xs text-slate-400">Ask an admin to change plan</p>
              )}
            </div>
          );
        })}
      </div>
      {msg && <p className="mt-4 text-sm text-slate-600">{msg}</p>}
    </div>
  );
}

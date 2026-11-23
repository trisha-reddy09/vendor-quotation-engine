"use client";

import Link from "next/link";
import { api } from "../src/lib/api";
import { useApi } from "../src/lib/useApi";
import { formatRupees } from "../src/lib/formatters";
import { ErrorBox, Loading } from "../components/StatusMessage";

type Quote = {
  id: number;
  vendor_name: string;
  quote_number: string;
  total_amount: number | null;
  lead_time_days: number | null;
};

// Loads vendors and quotes together so the cards update in one go.
async function loadDashboard() {
  const [vendors, quotes] = await Promise.all([api.vendors(), api.quoteComparison()]);
  return { vendors, quotes };
}

export default function Home() {
  const { data, error, loading, reload } = useApi(loadDashboard);

  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;

  const vendors = data?.vendors || [];
  const quotes: Quote[] = data?.quotes || [];
  const amounts = quotes.map((q) => q.total_amount).filter((a): a is number => a != null);
  const leads = quotes.map((q) => q.lead_time_days).filter((d): d is number => d != null);
  const cheapest = quotes.find((q) => q.total_amount === Math.min(...amounts));

  const cards = [
    { title: "Total Vendors", value: vendors.length, note: "Registered in PostgreSQL", color: "border-indigo-200 text-indigo-700" },
    { title: "Total Quotes", value: quotes.length, note: "Quotations received", color: "border-blue-200 text-blue-700" },
    {
      title: "Lowest Quote",
      value: amounts.length ? formatRupees(Math.min(...amounts)) : "-",
      note: cheapest ? `${cheapest.vendor_name} (${cheapest.quote_number})` : "No quotes yet",
      color: "border-emerald-200 text-emerald-700",
    },
    {
      title: "Average Lead Time",
      value: leads.length ? (leads.reduce((a, b) => a + b, 0) / leads.length).toFixed(1) + " days" : "-",
      note: "Across all quotations",
      color: "border-teal-200 text-teal-700",
    },
  ];

  return (
    <div className="min-h-screen bg-slate-50 p-6 text-slate-800">
      <h1 className="mb-1 text-2xl font-bold text-slate-900">Dashboard</h1>
      <p className="mb-6 text-sm text-slate-500">
        Welcome to the Vendor Quotation Engine. Figures below are loaded live from the FastAPI backend.
      </p>

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((card) => (
          <div key={card.title} className={`rounded-xl border bg-white p-5 shadow-sm ${card.color}`}>
            <p className="text-sm font-semibold">{card.title}</p>
            <h2 className="mt-3 text-2xl font-bold">{card.value}</h2>
            <p className="mt-2 text-xs text-slate-500">{card.note}</p>
          </div>
        ))}
      </div>

      <div className="mt-8 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="mb-4 text-lg font-bold text-slate-800">Quick Actions</h2>
        <div className="flex flex-wrap gap-4">
          <Link href="/vendors" className="rounded-lg bg-indigo-700 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-800">
            View Vendors
          </Link>
          <Link href="/quote-comparison" className="rounded-lg bg-teal-700 px-5 py-3 text-sm font-semibold text-white hover:bg-teal-800">
            Compare Quotes
          </Link>
        </div>
      </div>
    </div>
  );
}

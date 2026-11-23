"use client";

import Link from "next/link";
import { api } from "../../src/lib/api";
import { useApi } from "../../src/lib/useApi";
import { formatDate, formatRupees } from "../../src/lib/formatters";
import { ErrorBox, Loading } from "../../components/StatusMessage";
import { can, useUser } from "../../src/lib/auth";

type RFQRow = {
  id: number;
  rfq_number: string;
  title: string;
  status: string;
  due_date: string | null;
  item_count: number;
  invited_count: number;
  quote_count: number;
  target_value: number;
  lowest_quote: number | null;
  awarded_vendor: string | null;
};

const STATUS_STYLE: Record<string, string> = {
  draft: "bg-slate-100 text-slate-700",
  open: "bg-blue-100 text-blue-800",
  closed: "bg-amber-100 text-amber-800",
  awarded: "bg-emerald-100 text-emerald-800",
  cancelled: "bg-rose-100 text-rose-800",
};

export default function RFQListPage() {
  const { data, error, loading, reload } = useApi(api.rfqs);
  const user = useUser();
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;
  const rfqs: RFQRow[] = data || [];

  return (
    <div className="min-h-screen bg-slate-50 p-6 text-slate-800">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="mb-1 text-2xl font-bold text-slate-900">Requests for Quotation</h1>
          <p className="text-sm text-slate-500">
            Each RFQ collects quotes for the same items, so vendors are ranked like-for-like.
          </p>
        </div>
        {can(user, "write") && <Link href="/rfqs/new" className="rounded-lg bg-indigo-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800">
          + New RFQ
        </Link>}
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {rfqs.map((r) => {
          const responded = r.invited_count ? Math.round((r.quote_count / r.invited_count) * 100) : 0;
          return (
            <Link key={r.id} href={`/rfqs/${r.id}`} className="block rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-300 hover:shadow">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="font-mono text-xs text-slate-500">{r.rfq_number}</p>
                  <h2 className="text-lg font-bold text-slate-900">{r.title}</h2>
                </div>
                <span className={`rounded-full px-2.5 py-1 text-xs font-semibold capitalize ${STATUS_STYLE[r.status]}`}>
                  {r.status}
                </span>
              </div>
              <div className="mt-4 grid grid-cols-3 gap-3 text-sm">
                <div>
                  <p className="text-xs text-slate-500">Target value</p>
                  <p className="font-semibold">{formatRupees(r.target_value)}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Lowest quote</p>
                  <p className="font-semibold">{r.lowest_quote == null ? "-" : formatRupees(r.lowest_quote)}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Due</p>
                  <p className="font-semibold">{formatDate(r.due_date)}</p>
                </div>
              </div>
              <div className="mt-4">
                <div className="flex justify-between text-xs text-slate-500">
                  <span>
                    {r.quote_count} of {r.invited_count} invited vendors quoted · {r.item_count} items
                  </span>
                  {r.awarded_vendor && <span className="font-semibold text-emerald-700">Awarded to {r.awarded_vendor}</span>}
                </div>
                <div className="mt-1 h-2 rounded bg-slate-100">
                  <div className="h-2 rounded bg-indigo-500" style={{ width: `${Math.min(responded, 100)}%` }} />
                </div>
              </div>
            </Link>
          );
        })}
      </div>
      {rfqs.length === 0 && <p className="mt-6 text-center text-slate-500">No RFQs yet.</p>}
    </div>
  );
}

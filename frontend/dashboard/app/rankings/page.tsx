"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "../../src/lib/api";
import { useApi } from "../../src/lib/useApi";
import { formatRupees } from "../../src/lib/formatters";
import { ErrorBox, Loading } from "../../components/StatusMessage";
import { can, useUser } from "../../src/lib/auth";

type Criterion = "price" | "lead_time" | "payment_terms" | "validity" | "reliability";
type Weights = Record<Criterion, number>;

type Ranked = {
  rank?: number;
  vendor_rank?: number;
  id: number;
  vendor_id: number;
  vendor_name: string;
  quote_number: string;
  total_amount: number | null;
  payment_terms: string | null;
  credit_days: number | null;
  lead_time_days: number | null;
  validity_days: number | null;
  reliability_index: number | null;
  scores: Weights;
  total_score: number;
  effective_cost: number | null;
  quote_count?: number;
  warnings: string[];
};

type Profile = {
  id: number;
  name: string;
  description: string | null;
  price_weight: number;
  lead_time_weight: number;
  payment_terms_weight: number;
  validity_weight: number;
  reliability_weight: number;
};

const CRITERIA: { key: Criterion; label: string; colour: string; help: string }[] = [
  { key: "price", label: "Price", colour: "bg-indigo-500", help: "Lower total amount" },
  { key: "lead_time", label: "Lead time", colour: "bg-teal-500", help: "Faster delivery" },
  { key: "payment_terms", label: "Payment terms", colour: "bg-amber-500", help: "Longer credit period" },
  { key: "validity", label: "Validity", colour: "bg-rose-400", help: "Quote stays valid longer" },
  { key: "reliability", label: "Reliability", colour: "bg-sky-500", help: "On-time, low-defect history" },
];

const DEFAULT_WEIGHTS: Weights = { price: 40, lead_time: 20, payment_terms: 15, validity: 5, reliability: 20 };

function profileWeights(p: Profile): Weights {
  return {
    price: p.price_weight,
    lead_time: p.lead_time_weight,
    payment_terms: p.payment_terms_weight,
    validity: p.validity_weight,
    reliability: p.reliability_weight,
  };
}

// Wait until the slider stops moving before asking the API to re-rank.
function useDebounced<T>(value: T, delay = 250) {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(t);
  }, [value, delay]);
  return debounced;
}

const loadProfiles = () => api.rankingProfiles();

export default function RankingsPage() {
  const [weights, setWeights] = useState<Weights>(DEFAULT_WEIGHTS);
  const [view, setView] = useState<"vendors" | "quotes">("vendors");
  const [order, setOrder] = useState<"score" | "price">("score");
  const [profileName, setProfileName] = useState("");
  const [message, setMessage] = useState("");
  const user = useUser();
  const debounced = useDebounced(weights);

  const loader = useCallback(
    () => (view === "vendors" ? api.rankedVendors(debounced) : api.rankedQuotes(debounced)),
    [view, debounced]
  );
  const { data, error, loading, reload } = useApi(loader);
  const profiles = useApi(loadProfiles);

  const total = Object.values(weights).reduce((a, b) => a + b, 0);
  const results: Ranked[] = data?.results || [];
  const rankOf = (r: Ranked) => (view === "vendors" ? r.vendor_rank : r.rank) ?? 0;

  // Position each row would have if we only looked at price, to show the movement.
  const priceOrder = [...results].sort((a, b) => (a.total_amount ?? Infinity) - (b.total_amount ?? Infinity));
  const priceRank = new Map(priceOrder.map((r, i) => [r.id, i + 1]));
  const rows = order === "score" ? results : priceOrder;
  const best = results[0];
  const appliedWeights: Weights = data?.weights || {};

  async function saveProfile() {
    if (!profileName.trim()) return;
    try {
      await api.createRankingProfile({
        name: profileName.trim(),
        description: "Saved from the dashboard",
        price_weight: weights.price,
        lead_time_weight: weights.lead_time,
        payment_terms_weight: weights.payment_terms,
        validity_weight: weights.validity,
        reliability_weight: weights.reliability,
      });
      setProfileName("");
      setMessage(`Saved profile "${profileName.trim()}"`);
      profiles.reload();
    } catch (err) {
      setMessage((err as Error).message);
    }
  }

  // The two criteria that contributed most to the winner's score.
  const reasons = best
    ? CRITERIA.map((c) => ({ ...c, points: (appliedWeights[c.key] || 0) * best.scores[c.key] }))
        .sort((a, b) => b.points - a.points)
        .slice(0, 2)
    : [];

  return (
    <div className="min-h-screen bg-slate-50 p-6 text-slate-800">
      <h1 className="mb-1 text-2xl font-bold text-slate-900">Vendor Rankings</h1>
      <p className="mb-5 text-sm text-slate-500">
        Adjust what matters for this purchase and the Python ranking engine re-orders the vendors instantly (
        <code className="rounded bg-slate-200 px-1">GET /rankings/{view}</code>).
      </p>

      <div className="mb-5 grid grid-cols-1 gap-5 xl:grid-cols-3">
        {/* Weight controls */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm xl:col-span-2">
          <div className="mb-4 flex flex-wrap items-center gap-2">
            <span className="text-sm font-semibold text-slate-700">Profiles:</span>
            {(profiles.data || []).map((p: Profile) => (
              <button
                key={p.id}
                title={p.description || ""}
                onClick={() => setWeights(profileWeights(p))}
                className="rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-800 hover:bg-indigo-100"
              >
                {p.name}
              </button>
            ))}
          </div>
          <div className="grid grid-cols-1 gap-x-8 gap-y-3 sm:grid-cols-2">
            {CRITERIA.map((c) => (
              <label key={c.key} className="block">
                <span className="flex items-center justify-between text-sm">
                  <span className="flex items-center gap-2 font-semibold">
                    <span className={`inline-block h-3 w-3 rounded-sm ${c.colour}`} />
                    {c.label}
                    <span className="text-xs font-normal text-slate-400">{c.help}</span>
                  </span>
                  <span className="font-mono text-xs text-slate-600">
                    {total ? Math.round((weights[c.key] / total) * 100) : 0}%
                  </span>
                </span>
                <input
                  type="range"
                  min={0}
                  max={100}
                  value={weights[c.key]}
                  onChange={(e) => setWeights({ ...weights, [c.key]: Number(e.target.value) })}
                  className="mt-1 w-full accent-indigo-600"
                />
              </label>
            ))}
          </div>
          {can(user, "write") && <div className="mt-4 flex flex-wrap items-center gap-2">
            <input
              value={profileName}
              onChange={(e) => setProfileName(e.target.value)}
              placeholder="Save these weights as..."
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
            <button
              onClick={saveProfile}
              className="rounded-lg bg-slate-800 px-3 py-1.5 text-sm font-semibold text-white hover:bg-slate-900"
            >
              Save profile
            </button>
            {message && <span className="text-xs text-slate-500">{message}</span>}
            {total === 0 && <span className="text-xs text-red-600">Set at least one weight above zero.</span>}
          </div>}
        </div>

        {/* Recommendation */}
        <div className="rounded-xl border-2 border-indigo-300 bg-gradient-to-br from-indigo-50 to-white p-5 shadow-sm">
          <p className="text-xs font-bold uppercase tracking-wider text-indigo-700">Recommended vendor</p>
          {best ? (
            <>
              <h2 className="mt-2 text-2xl font-bold text-slate-900">{best.vendor_name}</h2>
              <p className="text-sm text-slate-500">
                Quote {best.quote_number} · {best.total_amount == null ? "-" : formatRupees(best.total_amount)}
              </p>
              <p className="mt-3 text-4xl font-extrabold text-indigo-700">
                {best.total_score.toFixed(1)}
                <span className="text-base font-semibold text-slate-400"> / 100</span>
              </p>
              <p className="mt-3 text-sm text-slate-600">
                Strongest on <b>{reasons.map((r) => r.label.toLowerCase()).join(" and ")}</b>:{" "}
                {best.lead_time_days} days delivery, {best.payment_terms} terms, valid {best.validity_days} days.
              </p>
            </>
          ) : (
            <p className="mt-2 text-sm text-slate-500">No quotes to rank yet.</p>
          )}
        </div>
      </div>

      <div className="mb-4 flex flex-wrap items-center gap-2">
        {(
          [
            ["vendors", "Best quote per vendor"],
            ["quotes", "All quotes"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            onClick={() => setView(key)}
            className={`rounded-lg px-3 py-1.5 text-sm font-semibold ${
              view === key ? "bg-indigo-700 text-white" : "bg-white text-slate-700 ring-1 ring-slate-200"
            }`}
          >
            {label}
          </button>
        ))}
        <span className="mx-2 h-5 w-px bg-slate-300" />
        <span className="text-sm text-slate-600">Order by</span>
        {(
          [
            ["score", "Ranking score"],
            ["price", "Lowest price"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            onClick={() => setOrder(key)}
            className={`rounded-lg px-3 py-1.5 text-sm font-semibold ${
              order === key ? "bg-slate-800 text-white" : "bg-white text-slate-700 ring-1 ring-slate-200"
            }`}
          >
            {label}
          </button>
        ))}
        {loading && <span className="text-xs text-slate-400">Re-ranking...</span>}
      </div>

      {error ? (
        <ErrorBox message={error} onRetry={reload} />
      ) : !data ? (
        <Loading label="Scoring quotations..." />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="min-w-full text-left text-sm">
            <thead className="bg-slate-100 text-slate-700">
              <tr>
                <th className="px-3 py-3">Rank</th>
                <th className="px-3 py-3">Vs price</th>
                <th className="px-3 py-3">Vendor</th>
                <th className="px-3 py-3">Quote</th>
                <th className="px-3 py-3">Amount</th>
                <th className="px-3 py-3">Lead</th>
                <th className="px-3 py-3">Terms</th>
                <th className="px-3 py-3">Reliability</th>
                <th className="px-3 py-3 w-[260px]">Score breakdown</th>
                <th className="px-3 py-3">Score</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const move = (priceRank.get(r.id) ?? 0) - rankOf(r);
                return (
                  <tr key={r.id} className={`border-t border-slate-200 ${rankOf(r) === 1 ? "bg-indigo-50" : ""}`}>
                    <td className="px-3 py-2.5 font-bold text-indigo-700">#{rankOf(r)}</td>
                    <td className="px-3 py-2.5 text-xs font-semibold">
                      {move > 0 ? (
                        <span className="text-emerald-700">▲ {move}</span>
                      ) : move < 0 ? (
                        <span className="text-rose-700">▼ {-move}</span>
                      ) : (
                        <span className="text-slate-400">–</span>
                      )}
                    </td>
                    <td className="px-3 py-2.5 font-semibold">
                      <a href={`/vendors/${r.vendor_id}`} className="hover:text-indigo-700 hover:underline">{r.vendor_name}</a>
                      {view === "vendors" && (
                        <span className="ml-1 text-xs font-normal text-slate-400">({r.quote_count} {r.quote_count === 1 ? "quote" : "quotes"})</span>
                      )}
                    </td>
                    <td className="px-3 py-2.5 text-indigo-700">{r.quote_number}</td>
                    <td className="whitespace-nowrap px-3 py-2.5">
                      {r.total_amount == null ? "-" : formatRupees(r.total_amount)}
                    </td>
                    <td className="px-3 py-2.5">{r.lead_time_days ?? "-"}d</td>
                    <td className="px-3 py-2.5">{r.payment_terms ?? "-"}</td>
                    <td className="px-3 py-2.5 text-xs">
                      {r.reliability_index == null ? <span className="text-slate-400">new</span> : r.reliability_index.toFixed(0)}
                    </td>
                    <td className="px-3 py-2.5">
                      {/* Each segment = weight x criterion score, so the bar length is the total score */}
                      <div className="flex h-3 w-[240px] overflow-hidden rounded bg-slate-100">
                        {CRITERIA.map((c) => (
                          <div
                            key={c.key}
                            className={c.colour}
                            style={{ width: `${(appliedWeights[c.key] || 0) * r.scores[c.key] * 2.4}px` }}
                            title={`${c.label}: ${r.scores[c.key].toFixed(0)}/100 × ${Math.round((appliedWeights[c.key] || 0) * 100)}%`}
                          />
                        ))}
                      </div>
                    </td>
                    <td className="px-3 py-2.5 font-bold">{r.total_score.toFixed(1)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

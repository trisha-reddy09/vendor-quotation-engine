"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { api } from "../../src/lib/api";
import { saveSession } from "../../src/lib/auth";

export default function SignupPage() {
  const router = useRouter();
  const [form, setForm] = useState({ company_name: "", admin_name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const res = await api.signup(form);
      saveSession({ access_token: res.access_token, expires_at: res.expires_at, user: res.user });
      router.push("/subscription");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const input = "w-full rounded border px-3 py-2";
  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-slate-100 to-indigo-100">
      <form onSubmit={submit} className="w-[420px] space-y-3 rounded-xl bg-white p-8 text-gray-900 shadow-lg">
        <h1 className="text-xl font-bold">Start your free trial</h1>
        <p className="text-sm text-gray-500">14 days of the Professional plan, including AI PDF extraction. No card needed.</p>
        <input required className={input} placeholder="Company name" value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} />
        <input required className={input} placeholder="Your name" value={form.admin_name} onChange={(e) => setForm({ ...form, admin_name: e.target.value })} />
        <input required type="email" className={input} placeholder="Work email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        <input required type="password" minLength={10} className={input} placeholder="Password (10+ characters)" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        {error && <p className="text-sm text-red-600">{error}</p>}
        <button disabled={busy} className="w-full rounded bg-indigo-700 py-2 font-semibold text-white hover:bg-indigo-800 disabled:opacity-60">
          {busy ? "Creating your workspace..." : "Create company account"}
        </button>
        <p className="text-sm text-gray-600">
          Already have an account? <a href="/login" className="font-semibold text-blue-700 hover:underline">Sign in</a>
        </p>
      </form>
    </div>
  );
}

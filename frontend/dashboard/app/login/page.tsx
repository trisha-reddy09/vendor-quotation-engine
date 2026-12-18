"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { api } from "../../src/lib/api";
import { saveSession } from "../../src/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleLogin(e: FormEvent) {
    e.preventDefault();
    if (!email || !password) {
      setError("Please enter email and password");
      return;
    }
    setBusy(true);
    setError("");
    try {
      saveSession(await api.login(email, password));
      router.push("/");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-slate-100 to-indigo-100">
      <form onSubmit={handleLogin} className="w-96 space-y-4 rounded-xl bg-white p-8 text-gray-900 shadow-lg">
        <div>
          <h1 className="text-xl font-bold">Vendor Quotation Engine</h1>
          <p className="text-sm text-gray-500">Sign in with your company account</p>
        </div>
        <input
          className="w-full rounded border px-3 py-2"
          placeholder="Email"
          type="email"
          autoComplete="username"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <input
          className="w-full rounded border px-3 py-2"
          type="password"
          autoComplete="current-password"
          placeholder="Password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        {error && <p className="text-sm text-red-600">{error}</p>}
        <button disabled={busy} className="w-full rounded bg-blue-600 py-2 text-white hover:bg-blue-700 disabled:opacity-60">
          {busy ? "Signing in..." : "Login"}
        </button>
        <p className="text-xs text-gray-400">Access is role-based: admin, procurement, sales or executive.</p>
        <p className="border-t pt-3 text-sm text-gray-600">
          New company?{" "}
          <a href="/signup" className="font-semibold text-blue-700 hover:underline">Start a 14-day free trial</a>
        </p>
      </form>
    </div>
  );
}

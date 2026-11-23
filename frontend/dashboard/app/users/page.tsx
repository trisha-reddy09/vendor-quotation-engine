"use client";

import { useState, type FormEvent } from "react";
import { api } from "../../src/lib/api";
import { useApi } from "../../src/lib/useApi";
import { can, useUser, type Role } from "../../src/lib/auth";
import { ErrorBox, Loading } from "../../components/StatusMessage";

type UserRow = {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  last_login_at: string | null;
};

const ROLES: { role: Role; can: string }[] = [
  { role: "admin", can: "Everything, including user management" },
  { role: "procurement", can: "Vendors, quotes, RFQs, AI extraction, ranking profiles" },
  { role: "executive", can: "Read everything and award RFQs (approval)" },
  { role: "sales", can: "Read-only: vendors, rankings and RFQs for client proposals" },
];

const EMPTY = { email: "", full_name: "", password: "", role: "procurement" as Role };

export default function UsersPage() {
  const me = useUser();
  const { data, error, loading, reload } = useApi(api.users);
  const [form, setForm] = useState(EMPTY);
  const [msg, setMsg] = useState("");

  async function create(e: FormEvent) {
    e.preventDefault();
    setMsg("");
    try {
      await api.createUser(form);
      setMsg(`Created ${form.email}`);
      setForm(EMPTY);
      reload();
    } catch (err) {
      setMsg((err as Error).message);
    }
  }

  async function update(u: UserRow, change: Partial<UserRow>) {
    try {
      await api.updateUser(u.id, change);
      reload();
    } catch (err) {
      setMsg((err as Error).message);
    }
  }

  if (!can(me, "manageUsers")) return <ErrorBox message="Only administrators can manage users." />;
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;
  const users: UserRow[] = data || [];
  const input = "rounded-lg border border-slate-300 px-3 py-2 text-sm";

  return (
    <div className="min-h-screen bg-slate-50 p-6 text-slate-800">
      <h1 className="mb-1 text-2xl font-bold text-slate-900">Users &amp; Roles</h1>
      <p className="mb-5 text-sm text-slate-500">Role-based access control: what each team may see and change.</p>

      <div className="mb-5 grid grid-cols-1 gap-3 md:grid-cols-4">
        {ROLES.map((r) => (
          <div key={r.role} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <p className="font-bold capitalize">{r.role}</p>
            <p className="text-xs text-slate-500">{r.can}</p>
            <p className="mt-2 text-xs font-semibold text-indigo-700">{users.filter((u) => u.role === r.role).length} users</p>
          </div>
        ))}
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-slate-100 text-slate-700">
            <tr>
              <th className="px-4 py-3">Name</th><th className="px-4 py-3">Email</th><th className="px-4 py-3">Role</th>
              <th className="px-4 py-3">Status</th><th className="px-4 py-3">Last login</th><th className="px-4 py-3"></th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id} className={`border-t border-slate-200 ${u.is_active ? "" : "text-slate-400"}`}>
                <td className="px-4 py-2.5 font-semibold">{u.full_name}{u.id === me?.id && <span className="ml-1 text-xs text-indigo-600">(you)</span>}</td>
                <td className="px-4 py-2.5">{u.email}</td>
                <td className="px-4 py-2.5">
                  <select value={u.role} disabled={u.id === me?.id} onChange={(e) => update(u, { role: e.target.value as Role })} className="rounded border px-2 py-1 text-sm capitalize">
                    {ROLES.map((r) => <option key={r.role} value={r.role}>{r.role}</option>)}
                  </select>
                </td>
                <td className="px-4 py-2.5">
                  <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${u.is_active ? "bg-emerald-100 text-emerald-800" : "bg-slate-200 text-slate-600"}`}>
                    {u.is_active ? "active" : "disabled"}
                  </span>
                </td>
                <td className="px-4 py-2.5 text-xs">{u.last_login_at ? new Date(u.last_login_at).toLocaleString("en-IN") : "never"}</td>
                <td className="px-4 py-2.5 text-right">
                  {u.id !== me?.id && (
                    <button onClick={() => update(u, { is_active: !u.is_active })} className="rounded px-2 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-50">
                      {u.is_active ? "Disable" : "Enable"}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <form onSubmit={create} className="mt-4 grid grid-cols-1 gap-2 rounded-xl border border-indigo-200 bg-white p-4 shadow-sm md:grid-cols-5">
        <input required placeholder="Full name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className={input} />
        <input required type="email" placeholder="Email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className={input} />
        <input required type="password" minLength={10} placeholder="Temporary password (10+ chars)" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className={input} />
        <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })} className={`${input} capitalize`}>
          {ROLES.map((r) => <option key={r.role} value={r.role}>{r.role}</option>)}
        </select>
        <button className="rounded-lg bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800">Add user</button>
        {msg && <p className="text-sm text-slate-600 md:col-span-5">{msg}</p>}
      </form>
    </div>
  );
}

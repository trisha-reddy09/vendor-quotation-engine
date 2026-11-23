// Browser-side session handling (Sprint 11).
// The API returns a signed JWT; we keep it with the user's name and role in
// localStorage and send it as "Authorization: Bearer <token>" on every request.
"use client";

import { useSyncExternalStore } from "react";

export type Role = "admin" | "procurement" | "sales" | "executive";
export type SessionUser = { id: number; email: string; full_name: string; role: Role };
export type Session = { access_token: string; expires_at: string; user: SessionUser };

const KEY = "vqe_session";
const EVENT = "vqe-session";

// What each role may change in the UI. The API enforces the same rules - this only hides buttons.
export const PERMISSIONS = {
  write: ["admin", "procurement"] as Role[],   // vendors, quotes, RFQs, AI extraction, profiles
  approve: ["admin", "executive"] as Role[],   // award an RFQ
  manageUsers: ["admin"] as Role[],
};

export function getSession(): Session | null {
  if (typeof window === "undefined") return null;
  try {
    const s = JSON.parse(localStorage.getItem(KEY) || "null") as Session | null;
    if (!s || new Date(s.expires_at).getTime() <= Date.now()) return null;
    return s;
  } catch {
    return null;
  }
}

export function saveSession(s: Session) {
  localStorage.setItem(KEY, JSON.stringify(s));
  window.dispatchEvent(new Event(EVENT));
}

export function clearSession() {
  localStorage.removeItem(KEY);
  window.dispatchEvent(new Event(EVENT));
}

function subscribe(cb: () => void) {
  window.addEventListener("storage", cb);
  window.addEventListener(EVENT, cb);
  return () => {
    window.removeEventListener("storage", cb);
    window.removeEventListener(EVENT, cb);
  };
}

// Raw string snapshot keeps useSyncExternalStore stable between renders.
const raw = () => localStorage.getItem(KEY);

/** Current user (null when signed out). Re-renders when the session changes. */
export function useUser(): SessionUser | null {
  const value = useSyncExternalStore(subscribe, raw, () => null);
  if (!value) return null;
  return getSession()?.user ?? null;
}

export function can(user: SessionUser | null, action: keyof typeof PERMISSIONS): boolean {
  return !!user && PERMISSIONS[action].includes(user.role);
}

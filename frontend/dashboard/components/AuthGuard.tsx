"use client";

import { useEffect, useSyncExternalStore, type ReactNode } from "react";
import { useRouter } from "next/navigation";

function subscribe(callback: () => void) {
  window.addEventListener("storage", callback);
  return () => window.removeEventListener("storage", callback);
}

const noopSubscribe = () => () => {};

export default function AuthGuard({ children }: { children: ReactNode }) {
  const router = useRouter();

  // During hydration React uses the *server* snapshot (false) for the first
  // render. Redirecting on that value sent logged-in users back to /login on
  // every full page reload, so we wait until we are really in the browser.
  const hydrated = useSyncExternalStore(noopSubscribe, () => true, () => false);

  const loggedIn = useSyncExternalStore(
    subscribe,
    () => localStorage.getItem("loggedIn") === "true", // value in the browser
    () => false // value while the server renders
  );

  useEffect(() => {
    if (hydrated && !loggedIn) router.replace("/login");
  }, [hydrated, loggedIn, router]);

  return hydrated && loggedIn ? <>{children}</> : null;
}

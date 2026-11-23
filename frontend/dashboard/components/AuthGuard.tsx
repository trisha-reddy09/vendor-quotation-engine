"use client";

import { useEffect, useSyncExternalStore, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useUser } from "../src/lib/auth";

const noopSubscribe = () => () => {};

export default function AuthGuard({ children }: { children: ReactNode }) {
  const router = useRouter();
  // During hydration React uses the server snapshot first, so wait until we are
  // really in the browser before deciding (Sprint 4 fix).
  const hydrated = useSyncExternalStore(noopSubscribe, () => true, () => false);
  // A user exists only while a non-expired JWT is stored (Sprint 11).
  const user = useUser();

  useEffect(() => {
    if (hydrated && !user) router.replace("/login");
  }, [hydrated, user, router]);

  return hydrated && user ? <>{children}</> : null;
}

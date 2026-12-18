"use client";

import { useCallback, useEffect, useState } from "react";

type ApiState<T> = { data: T | null; error: string | null; loading: boolean };

// Loads data from the API and tracks loading / error state.
// `reload()` fetches again, e.g. after creating or deleting a record.
// The loader must be a stable function (defined outside the component).
export function useApi<T>(loader: () => Promise<T>) {
  const [state, setState] = useState<ApiState<T>>({ data: null, error: null, loading: true });
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let cancelled = false; // ignore answers that arrive after the page has moved on
    loader().then(
      (data) => !cancelled && setState({ data, error: null, loading: false }),
      (err: Error) => !cancelled && setState((s) => ({ ...s, error: err.message, loading: false }))
    );
    return () => {
      cancelled = true;
    };
  }, [loader, version]);

  const reload = useCallback(() => {
    setState((s) => ({ ...s, loading: true }));
    setVersion((v) => v + 1);
  }, []);

  return { ...state, reload };
}

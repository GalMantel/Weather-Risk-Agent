import { useCallback, useEffect, useRef, useState } from "react";

/** Fetch on mount / when deps change; keeps the previous data while reloading. */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[], opts: { pollMs?: number } = {}) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const fnRef = useRef(fn);
  fnRef.current = fn;

  const load = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    try {
      setData(await fnRef.current());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { void load(); }, deps);

  useEffect(() => {
    if (!opts.pollMs) return;
    const id = window.setInterval(() => void load(true), opts.pollMs);
    return () => window.clearInterval(id);
  }, [opts.pollMs, load]);

  return { data, error, loading, reload: load, setData };
}

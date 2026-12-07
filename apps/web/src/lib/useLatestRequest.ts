"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type RequestState<T> =
  | { status: "idle"; data: T | null }
  | { status: "loading"; data: T | null }
  | { status: "success"; data: T }
  | { status: "error"; data: T | null; error: unknown };

/**
 * Runs async requests where only the newest one may update state.
 * Older in-flight requests are aborted, and a late response from an
 * older request is ignored even if the transport ignores the abort.
 * Previous data is kept while loading so results do not disappear.
 */
export function useLatestRequest<T>() {
  const [state, setState] = useState<RequestState<T>>({ status: "idle", data: null });
  const seq = useRef(0);
  const controller = useRef<AbortController | null>(null);

  const run = useCallback((fn: (signal: AbortSignal) => Promise<T>) => {
    controller.current?.abort();
    const ctrl = new AbortController();
    controller.current = ctrl;
    const id = ++seq.current;
    setState((prev) => ({ status: "loading", data: prev.data }));
    fn(ctrl.signal).then(
      (data) => {
        if (id === seq.current) setState({ status: "success", data });
      },
      (error: unknown) => {
        if (id !== seq.current || ctrl.signal.aborted) return;
        setState((prev) => ({ status: "error", data: prev.data, error }));
      },
    );
  }, []);

  useEffect(() => () => controller.current?.abort(), []);

  return { state, run };
}

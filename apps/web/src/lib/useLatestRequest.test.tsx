import { act, renderHook, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { useLatestRequest } from "./useLatestRequest";

function deferred<T>() {
  let resolve!: (v: T) => void;
  let reject!: (e: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("useLatestRequest", () => {
  it("ignores a late response from an older request (A05)", async () => {
    const { result } = renderHook(() => useLatestRequest<string>());
    const slow = deferred<string>();
    const fast = deferred<string>();
    let firstSignal: AbortSignal | undefined;
    act(() => result.current.run((s) => ((firstSignal = s), slow.promise)));
    act(() => result.current.run(() => fast.promise));
    expect(firstSignal?.aborted).toBe(true);
    await act(async () => fast.resolve("new"));
    await act(async () => slow.resolve("old")); // transport ignored the abort
    expect(result.current.state).toEqual({ status: "success", data: "new" });
  });

  it("keeps previous data while loading and after an error", async () => {
    const { result } = renderHook(() => useLatestRequest<string>());
    await act(async () => result.current.run(() => Promise.resolve("first")));
    const pending = deferred<string>();
    act(() => result.current.run(() => pending.promise));
    expect(result.current.state).toEqual({ status: "loading", data: "first" });
    await act(async () => pending.reject(new Error("network")));
    await waitFor(() => expect(result.current.state.status).toBe("error"));
    expect(result.current.state.data).toBe("first");
  });
});

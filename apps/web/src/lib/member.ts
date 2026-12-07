"use client";

import type { components } from "@openaid/api-client";
import { useCallback, useEffect, useState } from "react";

import { ApiError, request } from "./api";
import { accessToken, clearSession, loadAuthConfig, loadSession, type AuthConfig } from "./auth";
import type { GuestPlan } from "./plan";

export type MemberPlan = components["schemas"]["PlanOut"];
export type MemberItem = components["schemas"]["ItemOut"];
export type MergeResult = components["schemas"]["MergeOut"];

function auth(token: string, init?: RequestInit): RequestInit {
  return { ...init, headers: { ...init?.headers, Authorization: `Bearer ${token}` } };
}

const json = (body: unknown, method = "POST"): RequestInit => ({ method, body: JSON.stringify(body) });
const path = (slug: string) => `/v1/me/plan/items/${encodeURIComponent(slug)}`;

export const memberApi = {
  plan: (t: string) => request<MemberPlan>("/v1/me/plan", auth(t)),
  save: (t: string, slug: string) => request<MemberPlan>(path(slug), auth(t, { method: "PUT" })),
  unsave: (t: string, slug: string) => fetchNoBody(path(slug), auth(t, { method: "DELETE" })),
  update: (t: string, slug: string, body: { note?: string | null; position?: number }) =>
    request<MemberPlan>(path(slug), auth(t, json(body, "PATCH"))),
  addStep: (t: string, slug: string, text: string) =>
    request<MemberPlan>(`${path(slug)}/steps`, auth(t, json({ text }))),
  updateStep: (t: string, id: number, body: { done?: boolean; text?: string }) =>
    request<MemberPlan>(`/v1/me/plan/steps/${id}`, auth(t, json(body, "PATCH"))),
  deleteStep: (t: string, id: number) => fetchNoBody(`/v1/me/plan/steps/${id}`, auth(t, { method: "DELETE" })),
  merge: (t: string, guest: GuestPlan) =>
    request<MergeResult>(
      "/v1/me/plan/merge",
      auth(
        t,
        json({
          items: guest.items.map((i) => ({
            slug: i.slug,
            steps: i.steps.map((s) => ({ kind: s.kind, text: s.text, done: s.done })),
          })),
        }),
      ),
    ),
  exportData: async (t: string): Promise<Blob> => {
    const res = await fetch("/api/v1/me/export", auth(t, { cache: "no-store" }));
    if (!res.ok) throw new ApiError(res.status, null);
    return res.blob();
  },
  deleteData: (t: string) => fetchNoBody("/v1/me/data", auth(t, { method: "DELETE" })),
};

async function fetchNoBody(p: string, init: RequestInit): Promise<void> {
  const res = await fetch(`/api${p}`, { ...init, cache: "no-store" });
  if (!res.ok) throw new ApiError(res.status, null);
}

export type MemberState =
  | { kind: "loading" }
  | { kind: "unavailable" }
  | { kind: "guest"; cfg: AuthConfig }
  | { kind: "member"; cfg: AuthConfig; email: string };

/**
 * Whether someone is signed in, and a `call` that runs a member request with a fresh token.
 * A 401 (expired or revoked session) clears the session and falls back to guest.
 */
export function useMember() {
  const [state, setState] = useState<MemberState>({ kind: "loading" });

  const refresh = useCallback(async () => {
    let cfg: AuthConfig | null = null;
    try {
      cfg = await loadAuthConfig();
    } catch {
      cfg = null;
    }
    if (!cfg) return setState({ kind: "unavailable" });
    const token = await accessToken(cfg);
    setState(token ? { kind: "member", cfg, email: loadSession()?.email ?? "" } : { kind: "guest", cfg });
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const call = useCallback(
    async <T>(fn: (token: string) => Promise<T>): Promise<T> => {
      if (state.kind !== "member") throw new ApiError(401, null);
      const token = await accessToken(state.cfg);
      if (!token) {
        setState({ kind: "guest", cfg: state.cfg });
        throw new ApiError(401, null);
      }
      try {
        return await fn(token);
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) {
          clearSession();
          setState({ kind: "guest", cfg: state.cfg });
        }
        throw e;
      }
    },
    [state],
  );

  return { state, call, refresh };
}

/** Editor API calls. Every call carries the staff access token; roles are checked by the API. */
import type { components } from "@openaid/api-client";

import { request } from "./api";

export type AdminService = components["schemas"]["AdminService"];
export type AdminServiceDetail = components["schemas"]["AdminServiceDetail"];
export type CorrectionItem = components["schemas"]["CorrectionItem"];
export type ServiceChanges = components["schemas"]["ServiceChanges"];
export type Me = components["schemas"]["Me"];
export type PublicationState = components["schemas"]["PublicationRequest"]["state"];

function withToken(token: string, init?: RequestInit): RequestInit {
  return { ...init, headers: { ...init?.headers, Authorization: `Bearer ${token}` } };
}

function post<T>(token: string, path: string, body: unknown, method = "POST"): Promise<T> {
  return request<T>(path, withToken(token, { method, body: JSON.stringify(body) }));
}

export const admin = {
  me: (token: string) => request<Me>("/v1/admin/me", withToken(token)),
  queue: (token: string, reviewState?: string) =>
    request<AdminService[]>(
      `/v1/admin/services${reviewState ? `?review_state=${encodeURIComponent(reviewState)}` : ""}`,
      withToken(token),
    ),
  detail: (token: string, id: number) => request<AdminServiceDetail>(`/v1/admin/services/${id}`, withToken(token)),
  edit: (token: string, id: number, expectedVersion: number, changes: ServiceChanges, note?: string) =>
    post<AdminService>(
      token,
      `/v1/admin/services/${id}`,
      { expected_version: expectedVersion, changes, note: note || null },
      "PATCH",
    ),
  review: (token: string, id: number, expectedVersion: number, note?: string) =>
    post<AdminService>(token, `/v1/admin/services/${id}/review`, {
      expected_version: expectedVersion,
      note: note || null,
    }),
  publication: (token: string, id: number, expectedVersion: number, state: PublicationState, note?: string) =>
    post<AdminService>(token, `/v1/admin/services/${id}/publication`, {
      expected_version: expectedVersion,
      state,
      note: note || null,
    }),
  corrections: (token: string, status: "open" | "resolved" | "dismissed" = "open") =>
    request<CorrectionItem[]>(`/v1/admin/corrections?status=${status}`, withToken(token)),
  updateCorrection: (token: string, id: number, status: "resolved" | "dismissed") =>
    post<CorrectionItem>(token, `/v1/admin/corrections/${id}`, { status }),
};

/**
 * Field-by-field differences between two revision snapshots. Only keys the newer snapshot
 * records are compared: import snapshots also carry sources and locations, which editor
 * snapshots do not, and that difference is not a change.
 */
export function snapshotDiff(
  before: Record<string, unknown> | null,
  after: Record<string, unknown>,
): { field: string; before: unknown; after: unknown }[] {
  const keys = Object.keys(after).sort();
  // Lists are compared as sets: imports keep source order, editor snapshots sort.
  const norm = (v: unknown) => JSON.stringify(Array.isArray(v) ? [...v].map(String).sort() : (v ?? null));
  return keys
    .filter((k) => norm(before?.[k]) !== norm(after[k]))
    .map((k) => ({ field: k, before: before?.[k] ?? null, after: after[k] ?? null }));
}

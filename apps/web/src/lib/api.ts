import type { components } from "@openaid/api-client";

export type SearchRequest = components["schemas"]["SearchRequest"];
export type SearchResponse = components["schemas"]["SearchResponse"];
export type ResultCard = components["schemas"]["ResultCard"];
export type ResourceDetail = components["schemas"]["ResourceDetail"];
export type Reason = components["schemas"]["Reason"];
export type Capabilities = components["schemas"]["Capabilities"];
export type ErrorBody = components["schemas"]["ErrorBody"];
export type AskRequest = components["schemas"]["AskRequest"];
export type AskResponse = components["schemas"]["AskResponse"];
export type Category = ResultCard["categories"][number];
export type DeliveryMode = NonNullable<ResultCard["delivery_modes"]>[number];
export type FeeFilter = NonNullable<SearchRequest["fees"]>[number];

export class ApiError extends Error {
  constructor(
    public status: number,
    public body: ErrorBody | null,
  ) {
    super(body?.message ?? `HTTP ${status}`);
  }
}

/** Server components call the API directly; the browser goes through the same-origin /api proxy. */
function baseUrl(): string {
  if (typeof window === "undefined") {
    return process.env.API_ORIGIN ?? "http://127.0.0.1:8000";
  }
  return "/api";
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${baseUrl()}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
    cache: "no-store",
  });
  if (!res.ok) {
    let body: ErrorBody | null = null;
    try {
      body = (await res.json()) as ErrorBody;
    } catch {
      body = null;
    }
    throw new ApiError(res.status, body);
  }
  return (await res.json()) as T;
}

const CAPS_TTL_MS = 60_000;
let capsCache: { at: number; value: Promise<Capabilities> } | null = null;

export const api = {
  // POST keeps free-text search out of URLs and access logs.
  search: (body: SearchRequest, signal?: AbortSignal) =>
    request<SearchResponse>("/v1/resources/search", { method: "POST", body: JSON.stringify(body), signal }),
  resource: (slug: string) => request<ResourceDetail>(`/v1/resources/${encodeURIComponent(slug)}`),
  // POST keeps the question out of URLs and access logs; it is never stored.
  ask: (body: AskRequest, signal?: AbortSignal) =>
    request<AskResponse>("/v1/assistant/ask", { method: "POST", body: JSON.stringify(body), signal }),
  // Every page's layout asks for these, and they only change on a redeploy: reuse one answer for
  // a minute instead of adding an API round trip to each page view. Failures are not kept.
  capabilities: (): Promise<Capabilities> => {
    const now = Date.now();
    if (capsCache && now - capsCache.at < CAPS_TTL_MS) return capsCache.value;
    const value = request<Capabilities>("/v1/capabilities");
    capsCache = { at: now, value };
    value.catch(() => {
      if (capsCache?.value === value) capsCache = null;
    });
    return value;
  },
  reportCorrection: (slug: string, body: { field: string; message: string }) =>
    request<{ id: number; status: string }>(`/v1/resources/${encodeURIComponent(slug)}/corrections`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
};

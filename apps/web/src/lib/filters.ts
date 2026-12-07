import type { Category, DeliveryMode, FeeFilter, SearchRequest } from "./api";

export const CATEGORIES: Category[] = [
  "legal",
  "health",
  "housing",
  "food",
  "benefits",
  "safety",
  "employment",
  "language_learning",
];
export const MODES: DeliveryMode[] = ["in_person", "phone", "online"];
export const FEES: FeeFilter[] = ["free", "sliding_scale", "fees_vary", "paid"];
export const PROVIDER_LANGUAGES = ["en", "es", "pl", "zh", "ar", "fr"];
export const LAUNCH_COUNTIES = ["IL-cook", "IL-dupage", "IL-kane", "IL-will"];

/** Filters that are safe to keep in a shareable URL. Free-text search is deliberately excluded. */
export type UrlFilters = Omit<SearchRequest, "q" | "page_size">;

function pick<T extends string>(values: string[], allowed: readonly T[]): T[] {
  return values.filter((v): v is T => (allowed as readonly string[]).includes(v));
}

export function parseFilters(params: URLSearchParams): UrlFilters {
  const list = (key: string) =>
    params
      .getAll(key)
      .flatMap((v) => v.split(","))
      .filter(Boolean);
  const page = Number.parseInt(params.get("page") ?? "1", 10);
  const area = params.get("area")?.slice(0, 80) || null;
  return {
    categories: pick(list("category"), CATEGORIES),
    area,
    languages: list("lang")
      .filter((l) => /^[a-z]{2,3}$/.test(l))
      .slice(0, 10),
    modes: pick(list("mode"), MODES),
    fees: pick(list("fee"), FEES),
    include_unknown: params.get("unknown") === "1",
    sort: params.get("sort") === "nearest" ? "nearest" : "relevance",
    page: Number.isFinite(page) && page > 0 ? Math.min(page, 1000) : 1,
  };
}

export function filtersToParams(f: Partial<UrlFilters>): URLSearchParams {
  const p = new URLSearchParams();
  if (f.categories?.length) p.set("category", f.categories.join(","));
  if (f.area) p.set("area", f.area);
  if (f.languages?.length) p.set("lang", f.languages.join(","));
  if (f.modes?.length) p.set("mode", f.modes.join(","));
  if (f.fees?.length) p.set("fee", f.fees.join(","));
  if (f.include_unknown) p.set("unknown", "1");
  if (f.sort === "nearest") p.set("sort", "nearest");
  if (f.page && f.page > 1) p.set("page", String(f.page));
  return p;
}

/** Search words live in this tab's session storage only, never in the URL. */
const Q_KEY = "openaid:q";
export function readSessionQuery(): string {
  try {
    return sessionStorage.getItem(Q_KEY) ?? "";
  } catch {
    return "";
  }
}
export function writeSessionQuery(q: string) {
  try {
    if (q) sessionStorage.setItem(Q_KEY, q);
    else sessionStorage.removeItem(Q_KEY);
  } catch {
    /* storage unavailable: search still works for this page view */
  }
}

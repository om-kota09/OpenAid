import type { ResourceDetail } from "./api";

/**
 * Guest plan kept in this tab's sessionStorage only.
 * It holds resource references, provider-listed steps and completion state.
 * Free-text notes are deliberately not stored for guests.
 */
export type StepKind = "contact" | "requirement" | "bring" | "suggestion";

export interface PlanStep {
  id: string;
  kind: StepKind;
  /** Provider text copied at the time the resource was added (never generated). */
  text: string | null;
  done: boolean;
}

export interface PlanItem {
  slug: string;
  name: string;
  organization: string;
  phone: string | null;
  version: number;
  checkedAt: string | null;
  addedAt: string;
  steps: PlanStep[];
}

export interface GuestPlan {
  v: 1;
  items: PlanItem[];
}

const KEY = "openaid:plan";
export const PLAN_EVENT = "openaid:plan-changed";

export function loadPlan(): GuestPlan {
  try {
    const raw = sessionStorage.getItem(KEY);
    if (!raw) return { v: 1, items: [] };
    const parsed = JSON.parse(raw) as GuestPlan;
    return parsed?.v === 1 && Array.isArray(parsed.items) ? parsed : { v: 1, items: [] };
  } catch {
    return { v: 1, items: [] };
  }
}

export function savePlan(plan: GuestPlan): boolean {
  try {
    if (plan.items.length === 0) sessionStorage.removeItem(KEY);
    else sessionStorage.setItem(KEY, JSON.stringify(plan));
    window.dispatchEvent(new Event(PLAN_EVENT));
    return true;
  } catch {
    return false;
  }
}

export function clearPlan() {
  try {
    sessionStorage.removeItem(KEY);
    sessionStorage.removeItem("openaid:q");
  } catch {
    /* nothing stored */
  }
  window.dispatchEvent(new Event(PLAN_EVENT));
}

export function itemFromResource(r: ResourceDetail, now = new Date()): PlanItem {
  const steps: PlanStep[] = [];
  let n = 0;
  const id = () => `${r.slug}-${n++}`;
  if (r.eligibility) steps.push({ id: id(), kind: "requirement", text: r.eligibility, done: false });
  for (const item of r.what_to_bring ?? []) steps.push({ id: id(), kind: "bring", text: item, done: false });
  steps.push({ id: id(), kind: "contact", text: r.phone ?? null, done: false });
  steps.push({ id: id(), kind: "suggestion", text: null, done: false });
  return {
    slug: r.slug,
    name: r.name,
    organization: r.organization,
    phone: r.phone ?? null,
    version: r.version,
    checkedAt: r.checked_at,
    addedAt: now.toISOString(),
    steps,
  };
}

export function addItem(plan: GuestPlan, item: PlanItem): GuestPlan {
  if (plan.items.some((i) => i.slug === item.slug)) return plan;
  return { ...plan, items: [...plan.items, item] };
}

export function removeItem(plan: GuestPlan, slug: string): GuestPlan {
  return { ...plan, items: plan.items.filter((i) => i.slug !== slug) };
}

export function toggleStep(plan: GuestPlan, slug: string, stepId: string): GuestPlan {
  return {
    ...plan,
    items: plan.items.map((i) =>
      i.slug !== slug ? i : { ...i, steps: i.steps.map((s) => (s.id === stepId ? { ...s, done: !s.done } : s)) },
    ),
  };
}

export function moveItem(plan: GuestPlan, slug: string, delta: -1 | 1): GuestPlan {
  const items = [...plan.items];
  const from = items.findIndex((i) => i.slug === slug);
  const to = from + delta;
  if (from < 0 || to < 0 || to >= items.length) return plan;
  [items[from], items[to]] = [items[to], items[from]];
  return { ...plan, items };
}

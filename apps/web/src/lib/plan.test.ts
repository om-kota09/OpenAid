import { describe, expect, it } from "vitest";

import type { ResourceDetail } from "./api";
import { addItem, itemFromResource, moveItem, removeItem, toggleStep, type GuestPlan } from "./plan";

const resource = (over: Partial<ResourceDetail> = {}) =>
  ({
    slug: "a",
    name: "A",
    organization: "Org",
    phone: "(312) 555-0100",
    version: 3,
    checked_at: "2026-09-02T15:00:00Z",
    eligibility: null,
    what_to_bring: null,
    ...over,
  }) as ResourceDetail;

describe("guest plan", () => {
  it("builds steps only from provider-listed facts, plus one labelled suggestion", () => {
    const item = itemFromResource(resource({ eligibility: "Kane residents", what_to_bring: ["Photo ID"] }));
    expect(item.steps.map((s) => [s.kind, s.text])).toEqual([
      ["requirement", "Kane residents"],
      ["bring", "Photo ID"],
      ["contact", "(312) 555-0100"],
      ["suggestion", null],
    ]);
    expect(item.version).toBe(3);
  });

  it("does not invent requirements when the provider lists none", () => {
    const kinds = itemFromResource(resource()).steps.map((s) => s.kind);
    expect(kinds).toEqual(["contact", "suggestion"]);
  });

  it("adds without duplicates, toggles, reorders and removes", () => {
    let plan: GuestPlan = { v: 1, items: [] };
    plan = addItem(plan, itemFromResource(resource()));
    plan = addItem(plan, itemFromResource(resource()));
    plan = addItem(plan, itemFromResource(resource({ slug: "b" })));
    expect(plan.items.map((i) => i.slug)).toEqual(["a", "b"]);
    plan = toggleStep(plan, "a", plan.items[0].steps[0].id);
    expect(plan.items[0].steps[0].done).toBe(true);
    plan = moveItem(plan, "b", -1);
    expect(plan.items.map((i) => i.slug)).toEqual(["b", "a"]);
    expect(moveItem(plan, "b", -1)).toBe(plan);
    plan = removeItem(plan, "b");
    expect(plan.items.map((i) => i.slug)).toEqual(["a"]);
  });
});

import { describe, expect, it } from "vitest";

import { snapshotDiff } from "./admin";

describe("snapshotDiff", () => {
  it("lists only changed fields, before and after", () => {
    const before = { name: "A", phone: "1", areas: ["IL-cook"] };
    const after = { name: "A", phone: "2", areas: ["IL-cook"] };
    expect(snapshotDiff(before, after)).toEqual([{ field: "phone", before: "1", after: "2" }]);
  });

  it("treats list order as no change (imports keep source order, editors sort)", () => {
    expect(snapshotDiff({ areas: ["IL-will", "IL-cook"] }, { areas: ["IL-cook", "IL-will"] })).toEqual([]);
  });

  it("ignores keys only the older snapshot has (import sources and locations)", () => {
    expect(snapshotDiff({ name: "A", sources: [{ source: "x" }] }, { name: "A" })).toEqual([]);
  });

  it("shows a cleared value as null", () => {
    expect(snapshotDiff({ phone: "1" }, { phone: null })).toEqual([{ field: "phone", before: "1", after: null }]);
  });
});

import { describe, expect, it } from "vitest";

import { filtersToParams, parseFilters } from "./filters";

describe("URL filters", () => {
  it("round-trips allowed filters and drops unknown values", () => {
    const parsed = parseFilters(
      new URLSearchParams("category=legal,bogus&area=Aurora&lang=es,EN!&mode=phone&fee=free&unknown=1&page=2"),
    );
    expect(parsed).toEqual({
      categories: ["legal"],
      area: "Aurora",
      languages: ["es"],
      modes: ["phone"],
      fees: ["free"],
      include_unknown: true,
      sort: "relevance",
      page: 2,
    });
    expect(filtersToParams(parsed).toString()).toBe(
      "category=legal&area=Aurora&lang=es&mode=phone&fee=free&unknown=1&page=2",
    );
  });

  it("keeps the nearest-office sort and ignores unknown sorts", () => {
    expect(parseFilters(new URLSearchParams("area=60123&sort=nearest")).sort).toBe("nearest");
    expect(parseFilters(new URLSearchParams("sort=cheapest")).sort).toBe("relevance");
    expect(filtersToParams({ area: "60123", sort: "nearest" }).toString()).toBe("area=60123&sort=nearest");
    expect(filtersToParams({ sort: "relevance" }).toString()).toBe("");
  });

  it("never serializes free-text search", () => {
    const params = filtersToParams({ q: "my A-number" } as never);
    expect(params.toString()).toBe("");
  });
});

import { describe, expect, it } from "vitest";

import { telHref } from "./phone";

describe("telHref", () => {
  it("keeps a plain number's digits", () => {
    expect(telHref("(312) 409-1555")).toBe("tel:3124091555");
    expect(telHref("773-292-4988")).toBe("tel:7732924988");
    expect(telHref("+1 800 318 2596")).toBe("tel:+18003182596");
  });

  it("dials an extension after a pause instead of joining its digits", () => {
    expect(telHref("(630) 892-4355 x8837")).toBe("tel:6308924355,8837");
    expect(telHref("(773) 973-4444 x 103")).toBe("tel:7739734444,103");
    expect(telHref("847-695-9050, ext. 300")).toBe("tel:8476959050,300");
    expect(telHref("(773) 282-1122 ext. 412")).toBe("tel:7732821122,412");
  });
});

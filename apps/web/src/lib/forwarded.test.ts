import { describe, expect, it } from "vitest";

import { trustedForwardedFor } from "./forwarded";

describe("trustedForwardedFor", () => {
  it("drops client-supplied values when no proxy is trusted", () => {
    expect(trustedForwardedFor("198.51.100.1", 0)).toBeNull();
    expect(trustedForwardedFor(null, 0)).toBeNull();
  });

  it("keeps the address appended by the nearest trusted proxy", () => {
    expect(trustedForwardedFor("198.51.100.1, 203.0.113.7", 1)).toBe("203.0.113.7");
    expect(trustedForwardedFor("198.51.100.1, 203.0.113.7, 10.0.0.2", 2)).toBe("203.0.113.7");
  });

  it("drops a chain shorter than the trusted proxy count", () => {
    expect(trustedForwardedFor("203.0.113.7", 2)).toBeNull();
    expect(trustedForwardedFor("", 1)).toBeNull();
  });

  it("treats invalid hop counts as zero", () => {
    expect(trustedForwardedFor("203.0.113.7", Number.NaN)).toBeNull();
    expect(trustedForwardedFor("203.0.113.7", -1)).toBeNull();
  });
});

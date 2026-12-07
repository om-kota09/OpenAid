import { describe, expect, it } from "vitest";

import { stagingAuthorized } from "./stagingAuth";

const header = (credentials: string) => `Basic ${btoa(credentials)}`;

describe("stagingAuthorized", () => {
  it("is open when no credentials are configured", () => {
    expect(stagingAuthorized(undefined, null)).toBe(true);
    expect(stagingAuthorized("", null)).toBe(true);
  });

  it("accepts only the configured credentials", () => {
    expect(stagingAuthorized("preview:s3cret-value", header("preview:s3cret-value"))).toBe(true);
    expect(stagingAuthorized("preview:s3cret-value", header("preview:wrong"))).toBe(false);
    expect(stagingAuthorized("preview:s3cret-value", header("preview:s3cret-value-longer"))).toBe(false);
  });

  it("rejects missing, non-Basic and malformed headers", () => {
    expect(stagingAuthorized("preview:s3cret-value", null)).toBe(false);
    expect(stagingAuthorized("preview:s3cret-value", "Bearer abc")).toBe(false);
    expect(stagingAuthorized("preview:s3cret-value", "Basic %%%not-base64")).toBe(false);
  });
});

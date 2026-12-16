import { describe, expect, it, vi } from "vitest";

import { shareListing } from "./ShareListing";

const URL = "https://example.test/en/resources/food-pantry";

describe("shareListing", () => {
  it("uses the phone's share sheet with only the listing's name and address", async () => {
    const share = vi.fn().mockResolvedValue(undefined);
    const writeText = vi.fn();
    expect(await shareListing("Food pantry", URL, { share, clipboard: { writeText } } as never)).toBe("shared");
    expect(share).toHaveBeenCalledExactlyOnceWith({ title: "Food pantry", url: URL });
    expect(writeText).not.toHaveBeenCalled();
  });

  it("closing the share sheet is not an error and copies nothing", async () => {
    const share = vi.fn().mockRejectedValue(new DOMException("closed", "AbortError"));
    const writeText = vi.fn();
    expect(await shareListing("Food pantry", URL, { share, clipboard: { writeText } } as never)).toBe("idle");
    expect(writeText).not.toHaveBeenCalled();
  });

  it("copies the link where there is no share sheet, and says when it cannot", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    expect(await shareListing("Food pantry", URL, { clipboard: { writeText } } as never)).toBe("copied");
    expect(writeText).toHaveBeenCalledWith(URL);
    const blocked = vi.fn().mockRejectedValue(new Error("denied"));
    expect(await shareListing("Food pantry", URL, { clipboard: { writeText: blocked } } as never)).toBe("failed");
  });
});

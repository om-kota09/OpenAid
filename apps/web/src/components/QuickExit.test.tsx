import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { getDictionary, locales } from "@/i18n";

import { QUICK_EXIT_URL, QuickExit, leaveNow } from "./QuickExit";

afterEach(() => {
  cleanup();
  sessionStorage.clear();
  document.documentElement.classList.remove("quick-exit");
});

describe("Quick exit", () => {
  it("is a button whose description says what leaving does and does not clear", () => {
    const t = getDictionary("en").common.quickExit;
    render(<QuickExit label={t.label} description={t.description} />);
    const button = screen.getByRole("button", { name: "Quick exit" });
    const description = document.getElementById(button.getAttribute("aria-describedby") ?? "");
    expect(description?.textContent).toMatch(/clears your search and plan from this tab/);
    expect(description?.textContent).toMatch(/history still lists the pages you visited/);
  });

  it("blanks the page, clears everything this tab keeps, then replaces the page", () => {
    sessionStorage.setItem("openaid.plan", '{"items":[{"slug":"shelter"}]}');
    sessionStorage.setItem("openaid.q", "domestic violence shelter");
    document.title = "Shelter · OpenAid";
    const go = vi.fn();

    leaveNow(go);

    expect(go).toHaveBeenCalledExactlyOnceWith(QUICK_EXIT_URL);
    expect(sessionStorage.length).toBe(0);
    expect(document.title).toBe("");
    expect(document.documentElement.classList.contains("quick-exit")).toBe(true);
  });

  it("still leaves when the browser blocks storage", () => {
    const clear = vi.spyOn(Storage.prototype, "clear").mockImplementation(() => {
      throw new DOMException("blocked", "SecurityError");
    });
    const go = vi.fn();
    leaveNow(go);
    expect(go).toHaveBeenCalledWith(QUICK_EXIT_URL);
    clear.mockRestore();
  });

  it("has a label and a description in every language", () => {
    for (const locale of locales) {
      const t = getDictionary(locale).common.quickExit;
      expect(t.label.trim().length, locale).toBeGreaterThan(0);
      expect(t.description.trim().length, locale).toBeGreaterThan(40);
    }
  });
});

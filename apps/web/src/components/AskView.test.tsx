import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { countyLabel } from "@/i18n";
import { api, type AskResponse } from "@/lib/api";
import { LAUNCH_COUNTIES } from "@/lib/filters";

import { AskView } from "./AskView";

function response(over: Partial<AskResponse>): AskResponse {
  return {
    area: null,
    clarification: null,
    limitations: [],
    next_steps: [],
    outcome: "insufficient_evidence",
    provider: "extractive",
    resources: [],
    sections: [],
    ...over,
  } as AskResponse;
}

function citation(id: string) {
  return {
    checked_at: null,
    organization: `Org ${id}`,
    publisher: null,
    review_state: "source_checked" as const,
    section: "overview" as const,
    service_name: `Service ${id}`,
    service_slug: `service-${id}`,
    source_id: id,
    source_url: null,
    text_locale: "en",
  };
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("AskView", () => {
  it("re-asks the question that was sent when an area is picked, not an edited one", async () => {
    const county = LAUNCH_COUNTIES[0];
    const ask = vi
      .spyOn(api, "ask")
      .mockResolvedValueOnce(
        response({ outcome: "needs_clarification", clarification: { code: "which_area", options: [county] } }),
      )
      .mockResolvedValueOnce(response({}));
    render(<AskView locale="en" />);

    const box = screen.getByRole("textbox");
    fireEvent.change(box, { target: { value: "food pantry near me" } });
    fireEvent.submit(box.closest("form")!);
    const pick = await screen.findByRole("button", { name: countyLabel(county, "en") });

    fireEvent.change(box, { target: { value: "x" } });
    fireEvent.click(pick);

    await waitFor(() => expect(ask).toHaveBeenCalledTimes(2));
    expect(ask.mock.calls[1][0]).toMatchObject({ question: "food pantry near me", area: county });
  });

  it("gives an answer quoted from two listings a single caption", async () => {
    vi.spyOn(api, "ask").mockResolvedValue(
      response({
        outcome: "answered",
        sections: [{ quote: "Open Mondays.", text: "Open Mondays.", citations: [citation("a"), citation("b")] }],
      }),
    );
    const { container } = render(<AskView locale="en" />);
    const box = screen.getByRole("textbox");
    fireEvent.change(box, { target: { value: "when is it open" } });
    fireEvent.submit(box.closest("form")!);

    await screen.findByText("Open Mondays.");
    const figure = container.querySelector("figure")!;
    expect(figure.querySelectorAll("figcaption")).toHaveLength(1);
    expect(figure.textContent).toContain("Service a");
    expect(figure.textContent).toContain("Service b");
  });

  it("shows the written answer first, then each listing with what it means and its quote", async () => {
    vi.spyOn(api, "ask").mockResolvedValue(
      response({
        outcome: "answered",
        summary: "Service a teaches English on Mondays.",
        sections: [{ quote: "Open Mondays.", text: "Classes meet on Mondays.", citations: [citation("a")] }],
      }),
    );
    const { container } = render(<AskView locale="en" />);
    const box = screen.getByRole("textbox");
    fireEvent.change(box, { target: { value: "english classes" } });
    fireEvent.submit(box.closest("form")!);

    const summary = await screen.findByText("Service a teaches English on Mondays.");
    const sources = screen.getByRole("heading", { name: "What the listings say" });
    expect(summary.compareDocumentPosition(sources) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByText(/Written by AI/)).toBeTruthy();
    const figure = container.querySelector("figure")!;
    expect(figure.textContent).toContain("Classes meet on Mondays.");
    expect(figure.querySelector("blockquote")!.textContent).toBe("Open Mondays.");
  });

  it("without a written answer shows only the quotes", async () => {
    vi.spyOn(api, "ask").mockResolvedValue(
      response({
        outcome: "answered",
        sections: [{ quote: "Open Mondays.", text: "Open Mondays.", citations: [citation("a")] }],
      }),
    );
    const { container } = render(<AskView locale="en" />);
    const box = screen.getByRole("textbox");
    fireEvent.change(box, { target: { value: "english classes" } });
    fireEvent.submit(box.closest("form")!);

    await screen.findByText("Open Mondays.");
    expect(screen.queryByRole("heading", { name: "Answer" })).toBeNull();
    expect(container.querySelector("figure")!.querySelectorAll("p")).toHaveLength(0);
  });
});

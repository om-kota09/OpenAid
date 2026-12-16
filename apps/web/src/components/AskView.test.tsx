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

  it("numbers each listing and links the answer's source list to its quoted card", async () => {
    vi.spyOn(api, "ask").mockResolvedValue(
      response({
        outcome: "answered",
        summary: "Two services teach English.",
        sections: [
          { quote: "Open Mondays.", text: "Classes on Mondays.", citations: [citation("a")] },
          { quote: "Open Fridays.", text: "Open Fridays.", citations: [citation("b")] },
        ],
      }),
    );
    const { container } = render(<AskView locale="en" />);
    const box = screen.getByRole("textbox");
    fireEvent.change(box, { target: { value: "english classes" } });
    fireEvent.submit(box.closest("form")!);

    const list = await screen.findByRole("list", { name: "From these listings" });
    const links = Array.from(list.querySelectorAll("a"));
    expect(links.map((l) => l.textContent)).toEqual(["1Service a", "2Service b"]);
    for (const link of links) {
      expect(container.querySelector(link.getAttribute("href")!)?.tagName).toBe("FIGURE");
    }
    // The model's own sentence is labelled as AI; a card with only the quote has no label.
    const [first, second] = Array.from(container.querySelectorAll("figure"));
    expect(first.textContent).toContain("AI summary");
    expect(second.textContent).not.toContain("AI summary");
  });

  it("shows the shape of the answer while it is written, hidden from screen readers", async () => {
    vi.spyOn(api, "ask").mockReturnValue(new Promise(() => {}));
    const { container } = render(<AskView locale="en" />);
    const box = screen.getByRole("textbox");
    fireEvent.change(box, { target: { value: "english classes" } });
    fireEvent.submit(box.closest("form")!);

    expect((await screen.findByRole("status")).textContent).toMatch(/checking every quote/);
    const shapes = container.querySelectorAll(".skeleton");
    expect(shapes.length).toBeGreaterThan(0);
    for (const shape of shapes) expect(shape.closest("[aria-hidden='true']")).not.toBeNull();
  });

  it("puts the note that OpenAid can't decide eligibility before the quotes", async () => {
    vi.spyOn(api, "ask").mockResolvedValue(
      response({
        outcome: "answered",
        limitations: ["no_eligibility_determination"],
        sections: [{ quote: "Open Mondays.", text: "Open Mondays.", citations: [citation("a")] }],
      }),
    );
    const { container } = render(<AskView locale="en" />);
    const box = screen.getByRole("textbox");
    fireEvent.change(box, { target: { value: "do I qualify for help" } });
    fireEvent.submit(box.closest("form")!);

    const quote = await screen.findByText("Open Mondays.");
    const note = screen.getByText(/qualify/i, { selector: "p" });
    expect(note.compareDocumentPosition(quote) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    // Said once, not repeated in the notes after the answer.
    expect(container.textContent!.split(note.textContent!).length).toBe(2);
  });

  it("announces a short status, not the whole answer", async () => {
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
    expect(screen.getByRole("status").textContent).toBe("The response is below.");
    expect(container.querySelector("[aria-live]:not([role=status])")).toBeNull();
  });
});

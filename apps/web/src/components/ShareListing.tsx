"use client";

import { useState } from "react";

type Labels = { share: string; copied: string; copyFailed: string };
type Result = "idle" | "copied" | "failed";

/**
 * Shares the public address of a listing: the phone's share sheet where there is one (how
 * people pass details on, by text or chat apps), otherwise a copied link. Only the listing's
 * name and address are shared, never the person's search or plan.
 */
export async function shareListing(
  title: string,
  url: string,
  nav: Pick<Navigator, "share" | "clipboard"> = navigator,
): Promise<Result | "shared"> {
  if (typeof nav.share === "function") {
    try {
      await nav.share({ title, url });
      return "shared";
    } catch (e) {
      // Closing the share sheet is a choice, not a failure.
      if (e instanceof DOMException && e.name === "AbortError") return "idle";
    }
  }
  try {
    await nav.clipboard.writeText(url);
    return "copied";
  } catch {
    return "failed";
  }
}

export function ShareListing({ title, labels }: { title: string; labels: Labels }) {
  const [result, setResult] = useState<Result>("idle");

  async function onShare() {
    const url = `${window.location.origin}${window.location.pathname}`;
    const done = await shareListing(title, url);
    setResult(done === "shared" ? "idle" : done);
  }

  return (
    <div className="no-print grid gap-1">
      <button
        type="button"
        onClick={onShare}
        className="flex min-h-11 items-center justify-center gap-2 rounded-md border border-line bg-surface px-4 font-medium text-ink hover:border-line-strong hover:bg-canvas"
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 20 20"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="size-4 shrink-0"
        >
          <path d="M10 12.5V3M6.5 6.5 10 3l3.5 3.5M5 9.5H4.5a1 1 0 0 0-1 1v5a1 1 0 0 0 1 1h11a1 1 0 0 0 1-1v-5a1 1 0 0 0-1-1H15" />
        </svg>
        {labels.share}
      </button>
      <p role="status" className="min-h-5 text-sm text-ink-muted">
        {result === "copied" ? labels.copied : result === "failed" ? labels.copyFailed : ""}
      </p>
    </div>
  );
}

"use client";

import { useId } from "react";

/** A plain page to land on: weather, which says nothing about why someone left. */
export const QUICK_EXIT_URL = "https://www.google.com/search?q=weather";

/**
 * Leaves the site at once, for someone who needs to hide what they were reading (domestic
 * violence help is one of the topics). The page is blanked first, everything this tab keeps
 * (search words, guest plan, sign-in) is cleared, and the current page is replaced in history,
 * so Back does not return to it. Earlier pages stay in the browser's history; the privacy page
 * says so, and so does the button's description.
 */
export function leaveNow(go: (url: string) => void = (url) => window.location.replace(url)) {
  document.documentElement.classList.add("quick-exit");
  document.title = "";
  try {
    sessionStorage.clear();
  } catch {
    // Storage can be blocked; leaving matters more than tidying.
  }
  go(QUICK_EXIT_URL);
}

export function QuickExit({ label, description }: { label: string; description: string }) {
  const descriptionId = useId();
  return (
    <>
      <button
        type="button"
        onClick={() => leaveNow()}
        aria-describedby={descriptionId}
        className="inline-flex min-h-11 items-center gap-1.5 rounded-md bg-ink px-3 text-[0.9375rem] font-semibold whitespace-nowrap text-white hover:bg-[#0e1f2b]"
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 20 20"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.7"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="size-4 shrink-0 rtl:-scale-x-100"
        >
          <path d="M8 3.5H4.5a1 1 0 0 0-1 1v11a1 1 0 0 0 1 1H8M12.5 6.5 16 10l-3.5 3.5M16 10H7.5" />
        </svg>
        {label}
      </button>
      <span id={descriptionId} hidden>
        {description}
      </span>
    </>
  );
}

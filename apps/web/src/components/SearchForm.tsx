"use client";

import { useRouter } from "next/navigation";
import { useId, useState } from "react";

import { getDictionary, type Locale } from "@/i18n";
import { filtersToParams, writeSessionQuery } from "@/lib/filters";

import { PinIcon, SearchIcon } from "./Icons";

/** The home page search: what and where in one bar, both optional. */
export function SearchForm({ locale }: { locale: Locale }) {
  const t = getDictionary(locale);
  const router = useRouter();
  const [q, setQ] = useState("");
  const [area, setArea] = useState("");
  const needId = useId();
  const areaId = useId();
  const hintId = useId();

  function submit(e: React.FormEvent) {
    e.preventDefault();
    writeSessionQuery(q.trim());
    const params = filtersToParams({ area: area.trim() || null });
    router.push(`/${locale}/resources${params.size ? `?${params}` : ""}`);
  }

  // Each half is a label wrapping its field, so the whole area is clickable and the label stays visible.
  const field =
    "group/field relative grid cursor-text gap-0.5 rounded-[14px] px-4 py-3 transition-colors duration-150 hover:bg-canvas focus-within:bg-canvas focus-within:ring-2 focus-within:ring-primary";
  const input =
    "!min-h-0 w-full text-ellipsis !border-0 !bg-transparent p-0 text-base text-ink !shadow-none outline-none placeholder:text-[#6b7780] focus:!ring-0";

  return (
    <div className="grid gap-2.5">
      <form
        onSubmit={submit}
        role="search"
        className="grid gap-1 rounded-[22px] border border-line bg-surface p-2 shadow-[var(--shadow-raised)] md:grid-cols-[1.5fr_auto_1fr_auto] md:items-center"
      >
        <label htmlFor={needId} className={field}>
          <span className="text-sm font-semibold text-ink">{t.home.needLabel}</span>
          <span className="flex items-center gap-2">
            <SearchIcon className="size-5 shrink-0 text-ink-muted" />
            <input
              id={needId}
              type="search"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              maxLength={200}
              autoComplete="off"
              placeholder={t.home.needPlaceholder}
              aria-describedby={hintId}
              className={input}
            />
          </span>
        </label>
        <span aria-hidden="true" className="mx-4 h-px bg-line md:mx-0 md:h-10 md:w-px" />
        <label htmlFor={areaId} className={field}>
          <span className="text-sm font-semibold text-ink">{t.home.areaLabel}</span>
          <span className="flex items-center gap-2">
            <PinIcon className="size-5 shrink-0 text-ink-muted" />
            <input
              id={areaId}
              value={area}
              onChange={(e) => setArea(e.target.value)}
              maxLength={80}
              autoComplete="address-level2"
              placeholder={t.home.areaPlaceholder}
              aria-describedby={hintId}
              className={input}
            />
          </span>
        </label>
        <button
          type="submit"
          className="mt-1 flex min-h-13 items-center justify-center gap-2 rounded-[14px] bg-primary px-7 text-lg font-semibold text-white shadow-sm hover:bg-primary-strong md:mt-0 md:min-h-14"
        >
          <SearchIcon className="size-5" />
          {t.home.submit}
        </button>
      </form>
      <p id={hintId} className="px-2 text-sm text-ink-muted">
        {t.home.searchHint}
      </p>
    </div>
  );
}

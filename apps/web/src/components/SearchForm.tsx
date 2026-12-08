"use client";

import { useRouter } from "next/navigation";
import { useId, useState } from "react";

import { getDictionary, type Locale } from "@/i18n";
import { filtersToParams, writeSessionQuery } from "@/lib/filters";

import { PinIcon, SearchIcon } from "./Icons";

export function SearchForm({ locale }: { locale: Locale }) {
  const t = getDictionary(locale);
  const router = useRouter();
  const [q, setQ] = useState("");
  const [area, setArea] = useState("");
  const needId = useId();
  const areaId = useId();

  function submit(e: React.FormEvent) {
    e.preventDefault();
    writeSessionQuery(q.trim());
    const params = filtersToParams({ area: area.trim() || null });
    router.push(`/${locale}/resources${params.size ? `?${params}` : ""}`);
  }

  return (
    <form
      onSubmit={submit}
      role="search"
      className="card grid gap-4 p-4 shadow-[var(--shadow-raised)] sm:p-6 md:grid-cols-[1.6fr_1.1fr_auto] md:items-start"
    >
      <div className="grid gap-1">
        <label htmlFor={needId} className="font-semibold">
          {t.home.needLabel}
        </label>
        <div className="relative">
          <SearchIcon className="pointer-events-none absolute start-3 top-1/2 size-5 -translate-y-1/2 text-ink-muted" />
          <input
            id={needId}
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            maxLength={200}
            autoComplete="off"
            placeholder={t.home.needPlaceholder}
            aria-describedby={`${needId}-hint`}
            className="min-h-12 w-full rounded-md border border-field bg-surface ps-10 pe-3"
          />
        </div>
        <p id={`${needId}-hint`} className="text-sm text-ink-muted">
          {t.home.needHint}
        </p>
      </div>
      <div className="grid gap-1">
        <label htmlFor={areaId} className="font-semibold">
          {t.home.areaLabel}
        </label>
        <div className="relative">
          <PinIcon className="pointer-events-none absolute start-3 top-1/2 size-5 -translate-y-1/2 text-ink-muted" />
          <input
            id={areaId}
            value={area}
            onChange={(e) => setArea(e.target.value)}
            maxLength={80}
            autoComplete="address-level2"
            placeholder={t.home.areaPlaceholder}
            aria-describedby={`${areaId}-hint`}
            className="min-h-12 w-full rounded-md border border-field bg-surface ps-10 pe-3"
          />
        </div>
        <p id={`${areaId}-hint`} className="text-sm text-ink-muted">
          {t.home.areaHint}
        </p>
      </div>
      <button
        type="submit"
        className="flex min-h-12 items-center justify-center gap-2 rounded-md bg-primary px-7 font-semibold text-white shadow-sm hover:bg-primary-strong md:mt-[1.85rem]"
      >
        {t.home.submit}
      </button>
    </form>
  );
}

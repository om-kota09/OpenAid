"use client";

import { useRouter } from "next/navigation";
import { useId, useState } from "react";

import { getDictionary, type Locale } from "@/i18n";
import { filtersToParams, writeSessionQuery } from "@/lib/filters";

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
      className="grid gap-4 rounded-[var(--radius-card)] border border-line bg-surface p-4 sm:p-6 md:grid-cols-[2fr_1.3fr_auto] md:items-end"
    >
      <div className="grid gap-1">
        <label htmlFor={needId} className="font-semibold">
          {t.home.needLabel}
        </label>
        <input
          id={needId}
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          maxLength={200}
          autoComplete="off"
          placeholder={t.home.needPlaceholder}
          aria-describedby={`${needId}-hint`}
          className="min-h-11 rounded-md border border-[#8a969e] bg-surface px-3"
        />
        <p id={`${needId}-hint`} className="text-sm text-ink-muted">
          {t.home.needHint}
        </p>
      </div>
      <div className="grid gap-1">
        <label htmlFor={areaId} className="font-semibold">
          {t.home.areaLabel}
        </label>
        <input
          id={areaId}
          value={area}
          onChange={(e) => setArea(e.target.value)}
          maxLength={80}
          autoComplete="address-level2"
          placeholder={t.home.areaPlaceholder}
          aria-describedby={`${areaId}-hint`}
          className="min-h-11 rounded-md border border-[#8a969e] bg-surface px-3"
        />
        <p id={`${areaId}-hint`} className="text-sm text-ink-muted">
          {t.home.areaHint}
        </p>
      </div>
      <button
        type="submit"
        className="min-h-11 rounded-md bg-primary px-6 font-semibold text-white hover:bg-primary-strong md:mb-7"
      >
        {t.home.submit}
      </button>
    </form>
  );
}

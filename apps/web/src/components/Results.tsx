"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useId, useMemo, useRef, useState } from "react";

import { countyLabel, formatList, getDictionary, languageName, type Locale } from "@/i18n";
import { ApiError, api, type SearchResponse } from "@/lib/api";
import {
  CATEGORIES,
  FEES,
  LAUNCH_COUNTIES,
  MODES,
  PROVIDER_LANGUAGES,
  filtersToParams,
  parseFilters,
  readSessionQuery,
  writeSessionQuery,
  type UrlFilters,
} from "@/lib/filters";
import { useLatestRequest } from "@/lib/useLatestRequest";

import { OfficeMap, type OfficePoint } from "./OfficeMap";
import { CheckIcon, SearchIcon } from "./Icons";
import { ResultCardView } from "./ResultCardView";

const PAGE_SIZE = 10;

type ListKey = "categories" | "languages" | "modes" | "fees";

export function Results({ locale }: { locale: Locale }) {
  const t = getDictionary(locale);
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const paramString = params.toString();
  const urlFilters = useMemo(() => parseFilters(new URLSearchParams(paramString)), [paramString]);
  // Local copy updates immediately on input; the URL catches up asynchronously.
  const [filters, setFilters] = useState<UrlFilters>(urlFilters);
  useEffect(() => setFilters(urlFilters), [urlFilters]);

  const [q, setQ] = useState<string | null>(null); // null until session storage is read
  const [draftQ, setDraftQ] = useState("");
  // County codes in the URL ("IL-kane") are shown as their name ("Kane County").
  const areaLabel = (area: string | null | undefined) =>
    area && LAUNCH_COUNTIES.includes(area) ? countyLabel(area, locale) : (area ?? "");
  const [draftArea, setDraftArea] = useState(areaLabel(filters.area));
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [mapOpen, setMapOpen] = useState(false);
  const { state, run } = useLatestRequest<SearchResponse>();
  const headingRef = useRef<HTMLHeadingElement>(null);
  const qId = useId();
  const drawerId = useId();

  useEffect(() => {
    const stored = readSessionQuery();
    setQ(stored);
    setDraftQ(stored);
  }, []);

  // eslint-disable-next-line react-hooks/exhaustive-deps -- areaLabel only depends on locale
  useEffect(() => setDraftArea(areaLabel(filters.area)), [filters.area, locale]);

  useEffect(() => {
    if (q === null) return;
    run((signal) => api.search({ ...filters, q: q || null, page_size: PAGE_SIZE }, signal));
  }, [filters, q, run]);

  function update(next: Partial<UrlFilters>, keepPage = false) {
    const merged: UrlFilters = { ...filters, ...next, page: keepPage ? (next.page ?? filters.page) : 1 };
    setFilters(merged);
    const qs = filtersToParams(merged).toString();
    router.replace(`${pathname}${qs ? `?${qs}` : ""}`, { scroll: false });
  }

  function toggle(key: ListKey, value: string) {
    const current = (filters[key] ?? []) as string[];
    const next = current.includes(value) ? current.filter((v) => v !== value) : [...current, value];
    update({ [key]: next } as Partial<UrlFilters>);
  }

  function submitQuery(e: React.FormEvent) {
    e.preventDefault();
    const value = draftQ.trim();
    writeSessionQuery(value);
    setQ(value);
    if (filters.page !== 1) update({});
  }

  function relax(filter: string) {
    if (filter === "q") {
      writeSessionQuery("");
      setQ("");
      setDraftQ("");
      return;
    }
    if (filter === "include_unknown") return update({ include_unknown: true });
    if (filter === "area") return update({ area: null });
    update({ [filter]: [] } as Partial<UrlFilters>);
  }

  const data = state.data;
  const loading = state.status === "loading" || state.status === "idle";
  const areaError =
    state.status === "error" && state.error instanceof ApiError && state.error.status === 422
      ? state.error.body?.code
      : null;
  // Markers carry the card's place in the list, so the map and the list can be read together.
  const mapNumbers = new Map<number, number>();
  const officePoints: OfficePoint[] = [];
  data?.items.forEach((card, i) => {
    if (!card.points?.length) return;
    mapNumbers.set(card.id, i + 1);
    card.points.forEach((p) => officePoints.push({ ...p, n: i + 1 }));
  });
  const showList = !!data && data.items.length > 0 && !areaError;
  const totalPages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;
  const activeCount =
    (filters.categories?.length ?? 0) +
    (filters.languages?.length ?? 0) +
    (filters.modes?.length ?? 0) +
    (filters.fees?.length ?? 0) +
    (filters.area ? 1 : 0) +
    (filters.include_unknown ? 1 : 0);

  // Before React hydrates, a submit is the browser's own GET to `action`, which replaces the whole query
  // string. These hidden fields carry the current filters along so an early submit does not drop them.
  const hiddenFilters = (omit: string[] = []) =>
    [...filtersToParams({ ...filters, page: 1 })]
      .filter(([key]) => !omit.includes(key))
      .map(([key, value]) => <input key={key} type="hidden" name={key} value={value} />);

  // Rendered in the desktop sidebar and the phone drawer; ids take a prefix so they stay unique.
  const filterPanel = (where: "side" | "drawer") => (
    <div className="grid gap-6 divide-y divide-line [&>*:not(:first-child)]:pt-6">
      <form
        action={pathname}
        onSubmit={(e) => {
          e.preventDefault();
          const typed = draftArea.trim();
          // Unchanged label: keep the exact county code rather than re-resolving the name.
          update({ area: typed && typed === areaLabel(filters.area) ? filters.area : typed || null });
        }}
        className="grid gap-2"
      >
        {hiddenFilters(["area"])}
        <label htmlFor={`${drawerId}-${where}-area`} className="font-semibold">
          {t.results.area}
        </label>
        <input
          id={`${drawerId}-${where}-area`}
          name="area"
          value={draftArea}
          maxLength={80}
          onChange={(e) => setDraftArea(e.target.value)}
          className="min-h-11 rounded-md border border-field bg-surface px-3"
        />
        <button
          type="submit"
          className="min-h-11 rounded-md bg-ink px-3 font-semibold text-white hover:bg-primary-strong"
        >
          {t.results.areaApply}
        </button>
      </form>
      <CheckGroup
        legend={t.results.language}
        options={PROVIDER_LANGUAGES.map((l) => [l, languageName(l, locale)])}
        selected={filters.languages ?? []}
        onToggle={(v) => toggle("languages", v)}
      />
      <CheckGroup
        legend={t.results.mode}
        options={MODES.map((m) => [m, t.modes[m]])}
        selected={filters.modes ?? []}
        onToggle={(v) => toggle("modes", v)}
      />
      <CheckGroup
        legend={t.results.fee}
        options={FEES.map((f) => [f, t.results.feeOptions[f]])}
        selected={filters.fees ?? []}
        onToggle={(v) => toggle("fees", v)}
      />
      <div className="grid gap-1">
        <label className="flex min-h-11 items-start gap-3">
          <input
            type="checkbox"
            className="mt-1 size-5 shrink-0 accent-primary"
            checked={filters.include_unknown ?? false}
            onChange={(e) => update({ include_unknown: e.target.checked })}
            aria-describedby={`${drawerId}-${where}-unknown-hint`}
          />
          <span className="font-medium">{t.results.includeUnknown}</span>
        </label>
        <p id={`${drawerId}-${where}-unknown-hint`} className="text-sm text-ink-muted">
          {t.results.includeUnknownHint}
        </p>
      </div>
      {activeCount > 0 && (
        <button
          type="button"
          onClick={() => {
            setFilters(parseFilters(new URLSearchParams()));
            router.replace(pathname, { scroll: false });
          }}
          className="min-h-11 justify-self-start rounded-md px-3 font-medium text-primary-strong underline underline-offset-4"
        >
          {t.results.clearAll}
        </button>
      )}
    </div>
  );

  return (
    <div className="mx-auto grid max-w-6xl gap-8 px-4 py-8 sm:py-10">
      <div className="grid min-w-0 gap-5">
        <h1 ref={headingRef} className="page-title">
          {t.results.title}
        </h1>
        <form
          role="search"
          action={pathname}
          onSubmit={submitQuery}
          className="flex items-center gap-2 rounded-[18px] border border-line bg-surface p-1.5 shadow-[var(--shadow-raised)] focus-within:ring-2 focus-within:ring-primary"
        >
          {hiddenFilters()}
          {/* No name on purpose: search words never go into a URL (D-008), even on an early submit. */}
          <label htmlFor={qId} className="sr-only">
            {t.results.searchLabel}
          </label>
          <SearchIcon className="pointer-events-none ms-3 size-5 text-ink-muted" />
          <input
            id={qId}
            type="search"
            value={draftQ}
            maxLength={200}
            autoComplete="off"
            onChange={(e) => setDraftQ(e.target.value)}
            placeholder={t.home.needPlaceholder}
            className="!min-h-11 min-w-0 flex-1 text-ellipsis !border-0 !bg-transparent px-1 !shadow-none outline-none"
          />
          <button
            type="submit"
            className="min-h-11 rounded-[12px] bg-primary px-5 font-semibold text-white shadow-sm hover:bg-primary-strong sm:px-6"
          >
            {t.home.submit}
          </button>
        </form>
        <TopicChips
          legend={t.results.category}
          allLabel={t.results.allTopics}
          options={CATEGORIES.map((c) => [c, t.categories[c]])}
          selected={filters.categories ?? []}
          onToggle={(v) => toggle("categories", v)}
          onClear={() => update({ categories: [] })}
        />
      </div>

      <div className="grid gap-8 lg:grid-cols-[17.5rem_1fr]">
        <aside
          aria-label={t.results.filters}
          className="hidden self-start lg:sticky lg:top-24 lg:block lg:max-h-[calc(100vh-7rem)] lg:overflow-y-auto lg:pe-2"
        >
          <h2 className="mb-4 text-sm font-semibold tracking-wide text-ink-muted uppercase">{t.results.filters}</h2>
          {filterPanel("side")}
        </aside>

        <section aria-labelledby="results-heading" className="grid content-start gap-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 id="results-heading" className="text-lg font-semibold" aria-live="polite" aria-atomic="true">
              {data ? t.results.count(data.total) : t.results.loading}
            </h2>
            <button
              type="button"
              className="flex min-h-11 items-center gap-2 rounded-md border border-line-strong bg-surface px-4 font-medium hover:bg-canvas lg:hidden"
              aria-expanded={drawerOpen}
              aria-controls={`${drawerId}-drawer`}
              onClick={() => setDrawerOpen((o) => !o)}
            >
              {drawerOpen ? t.results.closeFilters : t.results.showFilters}
              {activeCount > 0 ? ` (${activeCount})` : ""}
            </button>
          </div>

          {drawerOpen && (
            <div id={`${drawerId}-drawer`} className="card p-4 lg:hidden">
              {filterPanel("drawer")}
            </div>
          )}

          {data?.corrected_query && (
            <Notice>
              <p>
                <bdi dir="auto">{t.results.corrected(data.corrected_query)}</bdi>
              </p>
            </Notice>
          )}

          {data?.partial_match && (
            <Notice>
              <p>{t.results.partial}</p>
            </Notice>
          )}

          {data?.area?.ambiguous && (
            <Notice>
              <p>
                {t.results.ambiguous(
                  data.area.query,
                  formatList(
                    data.area.counties.map((c) => countyLabel(c, locale)),
                    locale,
                  ),
                )}
              </p>
              <CountyButtons
                label={t.results.chooseCounty}
                counties={data.area.counties.filter((c) => LAUNCH_COUNTIES.includes(c))}
                locale={locale}
                onPick={(c) => update({ area: c })}
              />
            </Notice>
          )}
          {data?.area?.from_query && (
            <Notice>
              <p>
                <bdi dir="ltr">{t.results.areaFromQuery(data.area.query)}</bdi>
              </p>
            </Notice>
          )}
          {data?.area && !data.area.in_launch_region && <Notice>{t.results.outOfRegion}</Notice>}

          {areaError && (
            <Notice tone="error">
              <p>{areaError === "zip_not_supported" ? t.results.zipNotSupported : t.results.unknownArea}</p>
              <CountyButtons
                label={t.results.chooseCounty}
                counties={LAUNCH_COUNTIES}
                locale={locale}
                onPick={(c) => update({ area: c })}
              />
            </Notice>
          )}
          {state.status === "error" && !areaError && (
            <Notice tone="error">
              <p>
                {state.error instanceof ApiError && state.error.status === 429
                  ? t.results.rateLimited
                  : t.results.error}
              </p>
              <button
                type="button"
                className="mt-2 min-h-11 rounded-md border border-danger px-4 font-medium"
                onClick={() => run((signal) => api.search({ ...filters, q: q || null, page_size: PAGE_SIZE }, signal))}
              >
                {t.common.retry}
              </button>
            </Notice>
          )}

          {showList && data.area?.distances && (
            <div className="grid gap-1">
              <label className="flex flex-wrap items-center gap-2">
                <span className="font-medium">{t.results.sortLabel}</span>
                <select
                  value={filters.sort ?? "relevance"}
                  onChange={(e) => update({ sort: e.target.value === "nearest" ? "nearest" : "relevance" })}
                  className="min-h-11 rounded-md border border-field bg-surface px-3"
                >
                  <option value="relevance">{t.results.sortRelevance}</option>
                  <option value="nearest">{t.results.sortNearest}</option>
                </select>
              </label>
              <p className="text-sm text-ink-muted">{t.results.sortHint}</p>
            </div>
          )}

          {showList && (
            <OfficeMap
              points={officePoints}
              locale={locale}
              onToggle={setMapOpen}
              note={
                officePoints.length && mapNumbers.size < data.items.length
                  ? `${t.map.coverage} ${t.map.notOnMap}`
                  : t.map.coverage
              }
            />
          )}

          <div aria-busy={loading} className={`transition-opacity duration-200 ${loading && data ? "opacity-60" : ""}`}>
            {data && data.total === 0 && !areaError && (
              <div className="grid gap-3 card p-5">
                <h3 className="text-lg font-semibold">{t.results.emptyTitle}</h3>
                <p>{t.results.emptyBody}</p>
                {data.relaxations.length > 0 && (
                  <ul className="flex flex-wrap gap-2">
                    {data.relaxations.map((r) => (
                      <li key={r.filter}>
                        <button
                          type="button"
                          onClick={() => relax(r.filter)}
                          className="min-h-11 rounded-md border border-primary px-4 font-medium text-primary-strong hover:bg-primary-soft"
                        >
                          {t.results.relax[r.filter](r.count)}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
            {showList && (
              <ol className="grid gap-4">
                {data.items.map((card) => (
                  <li key={card.id}>
                    <ResultCardView
                      card={card}
                      locale={locale}
                      t={t}
                      mapNumber={mapOpen ? mapNumbers.get(card.id) : undefined}
                    />
                  </li>
                ))}
              </ol>
            )}
          </div>

          {data && totalPages > 1 && (
            <nav
              aria-label={t.results.page(filters.page ?? 1, totalPages)}
              className="flex items-center justify-between gap-2"
            >
              <button
                type="button"
                disabled={(filters.page ?? 1) <= 1}
                onClick={() => {
                  update({ page: (filters.page ?? 1) - 1 }, true);
                  headingRef.current?.scrollIntoView();
                }}
                className="min-h-11 rounded-md border border-line-strong bg-surface px-4 font-medium hover:bg-canvas disabled:opacity-40"
              >
                {t.results.prev}
              </button>
              <span className="text-sm text-ink-muted">{t.results.page(filters.page ?? 1, totalPages)}</span>
              <button
                type="button"
                disabled={(filters.page ?? 1) >= totalPages}
                onClick={() => {
                  update({ page: (filters.page ?? 1) + 1 }, true);
                  headingRef.current?.scrollIntoView();
                }}
                className="min-h-11 rounded-md border border-line-strong bg-surface px-4 font-medium hover:bg-canvas disabled:opacity-40"
              >
                {t.results.next}
              </button>
            </nav>
          )}
        </section>
      </div>
    </div>
  );
}

function CheckGroup({
  legend,
  options,
  selected,
  onToggle,
}: {
  legend: string;
  options: [string, string][];
  selected: string[];
  onToggle: (value: string) => void;
}) {
  return (
    <div>
      <fieldset className="grid gap-0.5">
        <legend className="mb-1.5 font-semibold">{legend}</legend>
        {options.map(([value, label]) => (
          <label
            key={value}
            className="-mx-2 flex min-h-11 cursor-pointer items-center gap-3 rounded-md px-2 hover:bg-canvas"
          >
            <input
              type="checkbox"
              className="size-5 shrink-0 accent-primary"
              checked={selected.includes(value)}
              onChange={() => onToggle(value)}
            />
            <span>{label}</span>
          </label>
        ))}
      </fieldset>
    </div>
  );
}

function Notice({ children, tone = "caution" }: { children: React.ReactNode; tone?: "caution" | "error" }) {
  const cls = tone === "error" ? "border-danger bg-danger-soft" : "border-caution bg-caution-soft";
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={`rounded-[var(--radius-md)] border-s-4 px-4 py-3 ${cls}`}
    >
      {children}
    </div>
  );
}

function CountyButtons({
  label,
  counties,
  locale,
  onPick,
}: {
  label: string;
  counties: string[];
  locale: Locale;
  onPick: (code: string) => void;
}) {
  if (counties.length === 0) return null;
  return (
    <div role="group" aria-label={label} className="mt-3 flex flex-wrap gap-2">
      {counties.map((c) => (
        <button
          key={c}
          type="button"
          onClick={() => onPick(c)}
          className="min-h-11 rounded-md border border-primary bg-surface px-4 font-medium text-primary-strong hover:bg-primary-soft"
        >
          {countyLabel(c, locale)}
        </button>
      ))}
    </div>
  );
}

/**
 * Topics as one row of chips above the list. Each chip is a real checkbox laid over its label,
 * so keyboard, screen readers and "check" all behave like the filter checkboxes.
 */
function TopicChips({
  legend,
  allLabel,
  options,
  selected,
  onToggle,
  onClear,
}: {
  legend: string;
  allLabel: string;
  options: [string, string][];
  selected: string[];
  onToggle: (value: string) => void;
  onClear: () => void;
}) {
  const chip =
    "relative inline-flex min-h-11 shrink-0 items-center gap-1.5 rounded-full border px-4 text-[0.9375rem] font-medium whitespace-nowrap transition-colors duration-150";
  const off = "border-line-strong bg-surface text-ink hover:border-ink-muted";
  const on = "border-primary-strong bg-primary-strong text-white";
  return (
    <fieldset className="min-w-0">
      <legend className="sr-only">{legend}</legend>
      <div className="flex gap-2 overflow-x-auto pb-1 [scrollbar-width:none] sm:flex-wrap sm:overflow-visible [&::-webkit-scrollbar]:hidden">
        <button
          type="button"
          aria-pressed={selected.length === 0}
          onClick={onClear}
          className={`${chip} ${selected.length === 0 ? on : off}`}
        >
          {allLabel}
        </button>
        {options.map(([value, label]) => {
          const checked = selected.includes(value);
          return (
            <label
              key={value}
              className={`${chip} ${checked ? on : off} cursor-pointer has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-focus`}
            >
              <input
                type="checkbox"
                checked={checked}
                onChange={() => onToggle(value)}
                className="absolute inset-0 size-full cursor-pointer appearance-none rounded-full opacity-0"
              />
              {checked && <CheckIcon className="size-4" />}
              {label}
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

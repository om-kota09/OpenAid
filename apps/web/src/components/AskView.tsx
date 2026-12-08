"use client";

import Link from "next/link";
import { useEffect, useId, useRef, useState } from "react";

import { countyLabel, formatDate, getDictionary, type Locale } from "@/i18n";
import { ApiError, api, type AskResponse, type Category } from "@/lib/api";
import { CATEGORIES, LAUNCH_COUNTIES, filtersToParams } from "@/lib/filters";
import { useLatestRequest } from "@/lib/useLatestRequest";

type Section = AskResponse["sections"][number];
type Limitation = keyof ReturnType<typeof getDictionary>["ask"]["limitations"];

/**
 * The question lives only in component state: it is sent once by POST and never written
 * to the URL or browser storage. All links come from backend-resolved citations; answer
 * text is rendered as plain text.
 */
export function AskView({ locale, external = null }: { locale: Locale; external?: string | null }) {
  const t = getDictionary(locale);
  const a = t.ask;
  const id = useId();
  const [question, setQuestion] = useState("");
  const [area, setArea] = useState("");
  const [tooShort, setTooShort] = useState(false);
  const { state, run } = useLatestRequest<AskResponse>();
  const resultRef = useRef<HTMLDivElement>(null);

  function submit(q = question, county = area) {
    if (q.trim().length < 3) {
      setTooShort(true);
      return;
    }
    setTooShort(false);
    run((signal) => api.ask({ question: q.trim(), locale, area: county || null }, signal));
  }

  useEffect(() => {
    if (state.status === "success" || state.status === "error") resultRef.current?.focus();
  }, [state.status]);

  const data = state.status === "success" ? state.data : null;
  const rateLimited = state.status === "error" && state.error instanceof ApiError && state.error.status === 429;

  return (
    <div className="mx-auto grid max-w-3xl gap-6 px-4 py-8">
      <div className="grid gap-2">
        <h1 className="text-3xl font-bold tracking-tight">{a.title}</h1>
        <p className="text-ink-muted">{a.intro}</p>
      </div>

      <form
        className="grid gap-4 rounded-[var(--radius-card)] border border-line bg-surface p-4 sm:p-6"
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        <div className="grid gap-1.5">
          <label htmlFor={`${id}-q`} className="font-semibold">
            {a.label}
          </label>
          <p id={`${id}-hint`} className="text-sm text-ink-muted">
            {a.hint}
            {external && <> {a.external.replace("{service}", external)}</>}
          </p>
          <textarea
            id={`${id}-q`}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            maxLength={300}
            rows={3}
            placeholder={a.placeholder}
            aria-describedby={`${id}-hint${tooShort ? ` ${id}-err` : ""}`}
            aria-invalid={tooShort || undefined}
            dir="auto"
            className="rounded-md border border-[#8a969e] bg-surface px-3 py-2"
          />
          {tooShort && (
            <p id={`${id}-err`} className="text-sm font-medium text-danger">
              {a.tooShort}
            </p>
          )}
        </div>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="grid gap-1.5">
            <label htmlFor={`${id}-area`} className="font-medium">
              {a.area}
            </label>
            <select
              id={`${id}-area`}
              value={area}
              onChange={(e) => setArea(e.target.value)}
              className="min-h-11 rounded-md border border-[#8a969e] bg-surface px-3"
            >
              <option value="">{a.anyArea}</option>
              {LAUNCH_COUNTIES.map((c) => (
                <option key={c} value={c}>
                  {countyLabel(c, locale)}
                </option>
              ))}
            </select>
          </div>
          <button
            type="submit"
            className="min-h-11 rounded-md bg-primary px-6 font-semibold text-white hover:bg-primary-strong"
          >
            {a.submit}
          </button>
        </div>
      </form>

      {state.status === "idle" && (
        <section aria-labelledby={`${id}-sugg`} className="grid gap-2">
          <h2 id={`${id}-sugg`} className="font-semibold">
            {a.suggestionsHeading}
          </h2>
          <ul className="flex flex-wrap gap-2">
            {a.suggestions.map((s) => (
              <li key={s}>
                <button
                  type="button"
                  onClick={() => {
                    setQuestion(s);
                    submit(s);
                  }}
                  dir="auto"
                  className="min-h-11 rounded-full border border-line bg-surface px-4 text-start hover:bg-primary-soft"
                >
                  {s}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <div
        ref={resultRef}
        tabIndex={-1}
        aria-live="polite"
        aria-busy={state.status === "loading"}
        className="grid gap-5 focus:outline-none"
      >
        {state.status === "loading" && <p className="text-ink-muted">{a.asking}</p>}
        {state.status === "error" && (
          <p role="alert" className="rounded-md border border-danger bg-danger-soft px-4 py-3 text-danger">
            {rateLimited ? a.rateLimited : a.error}
          </p>
        )}
        {data && (
          <Answer
            data={data}
            locale={locale}
            onArea={(county) => {
              setArea(county);
              submit(question, county);
            }}
          />
        )}
      </div>

      <p className="text-sm text-ink-muted">
        <Link href={`/${locale}/resources`} className="font-medium text-primary-strong underline underline-offset-4">
          {a.searchInstead}
        </Link>
      </p>
    </div>
  );
}

function Answer({ data, locale, onArea }: { data: AskResponse; locale: Locale; onArea: (county: string) => void }) {
  const t = getDictionary(locale);
  const a = t.ask;
  const notes = data.limitations
    .map((code) => a.limitations[code as Limitation])
    .filter((text): text is string => Boolean(text));
  const notVerified = data.limitations.includes("answer_not_verified");

  return (
    <>
      {data.outcome === "answered" && (
        <section aria-labelledby="ask-answer" className="grid gap-4">
          <div className="grid gap-1">
            <h2 id="ask-answer" className="text-xl font-semibold">
              {a.answerHeading}
            </h2>
            <p className="text-sm text-ink-muted">{a.answerNote}</p>
          </div>
          {data.sections.map((section, i) => (
            <SectionView key={i} section={section} locale={locale} />
          ))}
        </section>
      )}

      {data.outcome === "needs_clarification" && data.clarification && (
        <section
          aria-labelledby="ask-clarify"
          className="grid gap-3 rounded-[var(--radius-card)] border border-line bg-surface p-4"
        >
          <h2 id="ask-clarify" className="text-lg font-semibold">
            {data.clarification.code === "which_area" ? a.clarifyArea : a.clarifyNeed}
          </h2>
          <ul className="flex flex-wrap gap-2">
            {data.clarification.code === "which_area"
              ? data.clarification.options.map((c) => (
                  <li key={c}>
                    <button
                      type="button"
                      onClick={() => onArea(c)}
                      className="min-h-11 rounded-md border border-line bg-surface px-4 font-medium hover:bg-primary-soft"
                    >
                      {countyLabel(c, locale)}
                    </button>
                  </li>
                ))
              : data.clarification.options
                  .filter((c): c is Category => (CATEGORIES as string[]).includes(c))
                  .map((c) => (
                    <li key={c}>
                      <Link
                        href={`/${locale}/resources?${filtersToParams({ categories: [c] })}`}
                        className="flex min-h-11 items-center rounded-md border border-line bg-surface px-4 font-medium hover:bg-primary-soft"
                      >
                        {t.categories[c]}
                      </Link>
                    </li>
                  ))}
          </ul>
        </section>
      )}

      {(data.outcome === "insufficient_evidence" || data.outcome === "temporarily_unavailable") && (
        <section
          aria-labelledby="ask-none"
          className="grid gap-1 rounded-[var(--radius-card)] border border-line bg-surface p-4"
        >
          <h2 id="ask-none" className="text-lg font-semibold">
            {data.outcome === "temporarily_unavailable"
              ? a.unavailableTitle
              : notVerified
                ? a.notVerifiedTitle
                : a.noAnswerTitle}
          </h2>
          <p className="text-ink-muted">
            {data.outcome === "temporarily_unavailable"
              ? a.unavailableBody
              : notVerified
                ? a.notVerifiedBody
                : a.noAnswerBody}
          </p>
        </section>
      )}

      {data.next_steps.length > 0 && (
        <section aria-labelledby="ask-steps" className="grid gap-2">
          <h2 id="ask-steps" className="text-lg font-semibold">
            {a.stepsHeading}
          </h2>
          <ol className="grid list-decimal gap-2 ps-6">
            {data.next_steps.map((step) => (
              <li key={step.slug}>
                <Link
                  href={`/${locale}/resources/${step.slug}`}
                  className="font-medium text-primary-strong underline underline-offset-4"
                >
                  <bdi dir="auto">{a.stepContact(step.organization)}</bdi>
                </Link>
                {step.phone && (
                  <>
                    {" · "}
                    <a href={`tel:${step.phone.replace(/[^\d+]/g, "")}`} className="underline underline-offset-4">
                      <bdi dir="auto">{a.stepCall(step.phone)}</bdi>
                    </a>
                  </>
                )}
              </li>
            ))}
          </ol>
        </section>
      )}

      {data.outcome !== "answered" && data.resources.length > 0 && (
        <section aria-labelledby="ask-resources" className="grid gap-2">
          <h2 id="ask-resources" className="text-lg font-semibold">
            {a.resourcesHeading}
          </h2>
          <ul className="grid gap-2">
            {data.resources.map((r) => (
              <li key={r.slug}>
                <Link
                  href={`/${locale}/resources/${r.slug}`}
                  className="font-medium text-primary-strong underline underline-offset-4"
                >
                  <bdi lang="en" dir="auto">
                    {r.name}
                  </bdi>
                </Link>
                <span className="text-ink-muted">
                  {" · "}
                  <bdi lang="en" dir="auto">
                    {r.organization}
                  </bdi>
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {notes.length > 0 && (
        <ul className="grid gap-1 rounded-md bg-caution-soft px-4 py-3 text-sm text-ink">
          {notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      )}
    </>
  );
}

function SectionView({ section, locale }: { section: Section; locale: Locale }) {
  const t = getDictionary(locale);
  const a = t.ask;
  const first = section.citations[0];
  return (
    <figure className="grid gap-2 rounded-[var(--radius-card)] border border-line bg-surface p-4">
      <blockquote
        lang={first?.text_locale ?? "en"}
        dir="auto"
        className="border-s-4 border-primary ps-3 text-[1.05rem]"
      >
        {section.quote}
      </blockquote>
      {section.citations.map((c) => (
        <figcaption key={c.source_id} className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-ink-muted">
          <span>
            <bdi lang="en" dir="auto">
              {a.from(c.service_name, c.organization)}
            </bdi>
            {" · "}
            {a.sections[c.section]}
            {" · "}
            {c.checked_at ? a.checked(formatDate(c.checked_at, locale)) : a.notChecked}
          </span>
          <Link
            href={`/${locale}/resources/${c.service_slug}`}
            className="font-medium text-primary-strong underline underline-offset-4"
          >
            {a.viewService}
          </Link>
          {c.source_url && /^https:\/\//.test(c.source_url) && (
            <a
              href={c.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="font-medium text-primary-strong underline underline-offset-4"
            >
              {a.openSource}
            </a>
          )}
        </figcaption>
      ))}
    </figure>
  );
}

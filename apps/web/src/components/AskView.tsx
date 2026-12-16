"use client";

import Link from "next/link";
import { useEffect, useId, useRef, useState } from "react";

import { countyLabel, formatDate, getDictionary, localeDir, type Locale } from "@/i18n";
import { ApiError, api, type AskResponse, type Category } from "@/lib/api";
import { CATEGORIES, LAUNCH_COUNTIES, filtersToParams } from "@/lib/filters";
import { telHref } from "@/lib/phone";
import { useLatestRequest } from "@/lib/useLatestRequest";

import { ArrowIcon } from "./Icons";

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
  // The question last sent: picking an area re-asks it, even if the box was edited since.
  const askedRef = useRef("");

  function submit(q = question, county = area) {
    if (q.trim().length < 3) {
      setTooShort(true);
      return;
    }
    setTooShort(false);
    askedRef.current = q.trim();
    run((signal) => api.ask({ question: q.trim(), locale, area: county || null }, signal));
  }

  useEffect(() => {
    if (state.status === "success" || state.status === "error") resultRef.current?.focus();
  }, [state.status]);

  const data = state.status === "success" ? state.data : null;
  const rateLimited = state.status === "error" && state.error instanceof ApiError && state.error.status === 429;

  return (
    <div className="mx-auto grid max-w-3xl gap-8 px-4 py-8 sm:py-12">
      <div className="grid gap-3">
        <h1 className="page-title">{a.title}</h1>
        <p className="text-lg text-ink-muted">{a.intro}</p>
      </div>

      <form
        className="card grid gap-5 p-4 shadow-[var(--shadow-raised)] sm:p-6"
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
            onKeyDown={(e) => {
              // Enter sends; Shift+Enter adds a line. Never while an input method (Chinese,
              // Japanese, Korean) is still composing, where Enter confirms the characters.
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                e.currentTarget.form?.requestSubmit();
              }
            }}
            maxLength={300}
            rows={4}
            placeholder={a.placeholder}
            aria-describedby={`${id}-hint${tooShort ? ` ${id}-err` : ""}`}
            aria-invalid={tooShort || undefined}
            dir="auto"
            className="resize-y rounded-md border border-field bg-surface px-3 py-2.5 text-[1.05rem]"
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
              className="min-h-11 rounded-md border border-field bg-surface px-3"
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
            className="flex min-h-12 items-center gap-2 rounded-md bg-primary px-7 font-semibold text-white shadow-sm hover:bg-primary-strong"
          >
            {a.submit}
            <ArrowIcon />
          </button>
        </div>
      </form>

      {state.status === "idle" && (
        <section aria-labelledby={`${id}-sugg`} className="grid gap-2">
          <h2 id={`${id}-sugg`} className="text-sm font-semibold text-ink-muted">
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
                  className="min-h-11 rounded-full border border-line bg-surface px-4 py-2 text-start shadow-[var(--shadow-card)] hover:border-primary/40 hover:bg-primary-tint hover:text-primary-strong"
                >
                  {s}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* A short spoken status. The answer itself is not a live region: focus moves to it when
          it arrives, and a live region would read the whole answer a second time. */}
      <p role="status" className="sr-only">
        {state.status === "loading" ? a.asking : state.status === "success" ? a.ready : ""}
      </p>
      <div
        ref={resultRef}
        tabIndex={-1}
        aria-busy={state.status === "loading"}
        className="grid gap-5 focus:outline-none"
      >
        {state.status === "loading" && (
          <div className="grid gap-4">
            {/* Spoken by the status line above; shown here for sighted readers. */}
            <p aria-hidden="true" className="flex items-center gap-3 text-ink-muted">
              <span aria-hidden="true" className="flex gap-1">
                {[0, 1, 2].map((i) => (
                  <span
                    key={i}
                    className="size-1.5 animate-pulse rounded-full bg-primary"
                    style={{ animationDelay: `${i * 150}ms` }}
                  />
                ))}
              </span>
              {a.asking}
            </p>
            {/* The shape of the answer to come: a short answer, then quoted listings. */}
            <div aria-hidden="true" className="card grid gap-3 p-5">
              <span className="skeleton h-6 w-28" />
              <span className="skeleton h-4 w-full" />
              <span className="skeleton h-4 w-11/12" />
              <span className="skeleton h-4 w-3/5" />
            </div>
            {[0, 1].map((i) => (
              <div key={i} aria-hidden="true" className="card grid gap-3 p-5">
                <span className="skeleton h-4 w-2/3" />
                <span className="skeleton h-16 w-full" />
                <span className="skeleton h-3 w-1/3" />
              </div>
            ))}
          </div>
        )}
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
              submit(askedRef.current, county);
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
  // "OpenAid can't decide whether you qualify" comes first, before anything the person reads
  // as an answer; the other notes follow the answer.
  const eligibility = data.limitations.includes("no_eligibility_determination")
    ? a.limitations.no_eligibility_determination
    : null;
  const notes = data.limitations
    .filter((code) => code !== "no_eligibility_determination")
    .map((code) => a.limitations[code as Limitation])
    .filter((text): text is string => Boolean(text));
  const notVerified = data.limitations.includes("answer_not_verified");

  return (
    <>
      {eligibility && (
        <p className="rounded-[var(--radius-card)] border border-[#e8d3a3] bg-caution-soft px-4 py-3 font-medium text-ink">
          {eligibility}
        </p>
      )}
      {data.outcome === "answered" && data.summary && (
        <section aria-labelledby="ask-summary" className="card grid gap-3 p-5 shadow-[var(--shadow-raised)]">
          <h2 id="ask-summary" className="text-xl font-semibold">
            {a.summaryHeading}
          </h2>
          <p dir={localeDir(locale)} className="text-[1.05rem] leading-relaxed">
            {data.summary}
          </p>
          <p id="ask-summary-sources" className="text-sm font-medium text-ink-muted">
            {a.summarySources}
          </p>
          <ol aria-labelledby="ask-summary-sources" className="-mt-1 flex flex-wrap gap-2">
            {data.sections.map((section, i) => (
              <li key={i}>
                <a
                  href={`#ask-source-${i + 1}`}
                  className="inline-flex min-h-11 items-center gap-2 rounded-full border border-line bg-surface ps-1.5 pe-3.5 text-sm font-medium hover:border-line-strong hover:bg-primary-soft"
                >
                  <SourceNumber n={i + 1} />
                  <bdi lang="en" dir="auto">
                    {section.citations[0]?.service_name}
                  </bdi>
                </a>
              </li>
            ))}
          </ol>
          <p className="text-sm text-ink-muted">{a.summaryNote}</p>
        </section>
      )}

      {data.outcome === "answered" && (
        <section aria-labelledby="ask-answer" className="grid gap-4">
          <div className="grid gap-1">
            <h2 id="ask-answer" className="text-xl font-semibold">
              {a.answerHeading}
            </h2>
            <p className="text-sm text-ink-muted">{a.answerNote}</p>
          </div>
          {data.sections.map((section, i) => (
            <SectionView key={i} n={i + 1} section={section} locale={locale} />
          ))}
        </section>
      )}

      {data.outcome === "needs_clarification" && data.clarification && (
        <section aria-labelledby="ask-clarify" className="grid gap-3 card p-4">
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
        <section aria-labelledby="ask-none" className="grid gap-1 card p-4">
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
        <section aria-labelledby="ask-steps" className="card grid gap-3 p-5">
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
                    <a href={telHref(step.phone)} className="whitespace-nowrap underline underline-offset-4">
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
        <section aria-labelledby="ask-resources" className="card grid gap-3 p-5">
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
        <ul className="grid gap-1 rounded-[var(--radius-card)] border border-[#e8d3a3] bg-caution-soft px-4 py-3 text-sm text-ink">
          {notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      )}
    </>
  );
}

/** The number that ties a listing in the answer's source list to its quoted card. */
function SourceNumber({ n }: { n: number }) {
  return (
    <span className="grid size-7 shrink-0 place-items-center rounded-full bg-primary-soft text-sm font-semibold text-primary-strong">
      {n}
    </span>
  );
}

function SectionView({ n, section, locale }: { n: number; section: Section; locale: Locale }) {
  const t = getDictionary(locale);
  const a = t.ask;
  const first = section.citations[0];
  const ownWords = section.text.trim() !== section.quote.trim();
  return (
    <figure id={`ask-source-${n}`} className="card grid scroll-mt-36 gap-3 p-5">
      <div className="flex items-start gap-3">
        <SourceNumber n={n} />
        {ownWords && (
          // The model's sentence about this listing, held to the same checks as the summary.
          <p dir={localeDir(locale)} className="grid gap-0.5 font-medium">
            <span className="text-xs font-semibold tracking-wide text-ink-muted uppercase">{a.sectionAi}</span>
            {section.text}
          </p>
        )}
      </div>
      <blockquote
        lang={first?.text_locale ?? "en"}
        dir="auto"
        className="border-s-4 border-primary ps-4 text-[1.05rem] leading-relaxed"
      >
        {section.quote}
      </blockquote>
      {/* A figure takes one caption, so every citation shares it. */}
      <figcaption className="grid gap-3">
        {section.citations.map((c) => (
          <div
            key={c.source_id}
            className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-line pt-3 text-sm text-ink-muted"
          >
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
          </div>
        ))}
      </figcaption>
    </figure>
  );
}

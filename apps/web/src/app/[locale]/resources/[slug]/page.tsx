import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { AddToPlan } from "@/components/AddToPlan";
import { ShareListing } from "@/components/ShareListing";
import { CorrectionForm } from "@/components/CorrectionForm";
import { FeeBadge } from "@/components/labels";
import { ArrowIcon, CategoryIcon } from "@/components/Icons";
import { OfficeMap } from "@/components/OfficeMap";
import { countyLabel, formatDate, formatList, getDictionary, isLocale, languageName, type Locale } from "@/i18n";
import type { Dictionary } from "@/i18n/en";
import { ApiError, api, type ResourceDetail } from "@/lib/api";
import { telHref } from "@/lib/phone";

type Params = Promise<{ locale: string; slug: string }>;

async function load(slug: string): Promise<ResourceDetail | null> {
  try {
    return await api.resource(slug);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) return null;
    throw e;
  }
}

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { slug } = await params;
  const r = await load(slug);
  return r ? { title: r.name } : {};
}

function provenance(r: ResourceDetail, t: Dictionary, locale: Locale): string {
  const p = t.detail.provenance;
  if (r.review_state === "human_reviewed" && r.human_reviewed_at)
    return p.human_reviewed(formatDate(r.human_reviewed_at, locale));
  if (r.review_state === "source_checked" && r.source_checked_at)
    return p.source_checked(formatDate(r.source_checked_at, locale));
  if (r.review_state === "needs_recheck") {
    const last = r.source_checked_at ?? r.source_retrieved_at;
    return last ? p.needs_recheck(formatDate(last, locale)) : p.unreviewed();
  }
  return p.unreviewed();
}

export default async function ResourcePage({ params }: { params: Params }) {
  const { locale, slug } = await params;
  if (!isLocale(locale)) notFound();
  const t = getDictionary(locale);
  const r = await load(slug);
  if (!r) notFound();

  const showSpanish = locale === "es" && r.description_es;
  const contact = (where: string) => (
    <section aria-labelledby={`contact-${where}`} className="card grid gap-3 p-5 shadow-[var(--shadow-raised)]">
      <h2 id={`contact-${where}`} className="text-lg font-semibold">
        {t.detail.contact}
      </h2>
      {r.phone && (
        <a
          href={telHref(r.phone)}
          className="press flex min-h-12 flex-wrap items-center justify-center gap-x-1.5 rounded-md bg-primary px-4 font-semibold text-white shadow-sm hover:bg-primary-strong"
        >
          {t.detail.call("")} <bdi dir="ltr">{r.phone}</bdi>
        </a>
      )}
      {r.url && (
        <a
          href={r.url}
          rel="noopener noreferrer"
          target="_blank"
          className="press flex min-h-11 items-center justify-center rounded-md border border-primary bg-surface px-4 font-medium text-primary-strong hover:bg-primary-soft"
        >
          {t.detail.website}
        </a>
      )}
      {r.email && (
        <p>
          {t.detail.email}:{" "}
          <a href={`mailto:${r.email}`} className="text-primary-strong underline">
            <bdi dir="ltr">{r.email}</bdi>
          </a>
        </p>
      )}
      <AddToPlan resource={r} locale={locale} />
      <ShareListing
        title={r.name}
        labels={{ share: t.detail.share, copied: t.detail.shareCopied, copyFailed: t.detail.shareFailed }}
      />
      <p className="text-sm text-ink-muted">{t.detail.notAdvice}</p>
    </section>
  );

  return (
    <div className="mx-auto grid max-w-6xl gap-8 px-4 py-8">
      <Link
        href={`/${locale}/resources`}
        className="group no-print -ms-1 flex min-h-11 items-center gap-1.5 justify-self-start rounded-md px-1 font-medium text-primary-strong hover:underline hover:underline-offset-4"
      >
        <ArrowIcon className="size-4 -scale-x-100 transition-transform duration-200 group-hover:-translate-x-0.5 rtl:scale-x-100 rtl:group-hover:translate-x-0.5" />
        {t.detail.back}
      </Link>

      <header className="grid max-w-3xl gap-3">
        <p lang="en" dir="auto" className="eyebrow normal-case tracking-normal">
          {r.organization}
        </p>
        <h1 lang="en" dir="auto" className="page-title">
          {r.name}
        </h1>
        <div className="flex flex-wrap items-center gap-2">
          <FeeBadge fee={r.fee_status} t={t} />
          {r.categories.map((c) => (
            <span
              key={c}
              className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface px-2.5 py-0.5 text-sm"
            >
              <CategoryIcon category={c} className="size-4 text-primary-strong" />
              {t.categories[c]}
            </span>
          ))}
        </div>
      </header>

      <div className="grid gap-8 lg:grid-cols-[1fr_21rem] lg:items-start">
        <div className="grid gap-6">
          <div className="lg:hidden">{contact("top")}</div>

          <section className="grid max-w-3xl gap-2">
            {showSpanish ? (
              <>
                <p className="text-lg">{r.description_es}</p>
                <p className="text-sm text-ink-muted">{t.detail.spanishFromProvider}</p>
              </>
            ) : (
              <p className="text-lg" lang="en" dir="auto">
                {r.description}
              </p>
            )}
          </section>

          <Section id="serve" title={t.detail.whoTheyServe}>
            <dl className="grid divide-y divide-line">
              <Field label={t.detail.serviceArea}>
                {r.coverage ? (
                  formatList(
                    r.coverage.map((c) => countyLabel(c, locale)),
                    locale,
                  )
                ) : (
                  <Unknown>{t.results.coverageUnknown}</Unknown>
                )}
              </Field>
              <Field label={t.detail.eligibility}>
                {r.eligibility ? (
                  <span lang="en" dir="auto">
                    {r.eligibility}
                  </span>
                ) : (
                  <Unknown>{t.detail.eligibilityUnknown}</Unknown>
                )}
              </Field>
              <Field label={t.detail.fees}>
                <span className="grid gap-1">
                  <span>{t.fees[r.fee_status]}</span>
                  {r.fee_details && (
                    <span lang="en" dir="auto" className="text-ink-muted">
                      {r.fee_details}
                    </span>
                  )}
                </span>
              </Field>
              <Field label={t.detail.languages}>
                {r.languages ? (
                  formatList(
                    r.languages.map((l) => languageName(l, locale)),
                    locale,
                  )
                ) : (
                  <Unknown>{t.detail.languagesUnknown}</Unknown>
                )}
              </Field>
              <Field label={t.detail.modes}>
                {r.delivery_modes ? (
                  formatList(
                    r.delivery_modes.map((m) => t.modes[m]),
                    locale,
                  )
                ) : (
                  <Unknown>{t.detail.modesUnknown}</Unknown>
                )}
              </Field>
            </dl>
          </Section>

          <Section id="bring" title={t.detail.whatToBring}>
            {r.what_to_bring?.length ? (
              <ul lang="en" dir="auto" className="list-disc ps-6">
                {r.what_to_bring.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            ) : (
              <Unknown>{t.detail.whatToBringUnknown}</Unknown>
            )}
          </Section>

          {r.locations.length > 0 && (
            <Section id="locations" title={t.detail.locations}>
              {/* Numbered so the map markers (1, 2, ...) match this list. */}
              <ol className="grid list-decimal gap-3 ps-6">
                {r.locations.map((loc, i) => (
                  <li key={i} className="grid gap-0.5">
                    {loc.label && <span className="font-medium">{loc.label}</span>}
                    <span>
                      <bdi dir="auto">
                        {loc.address}, {loc.city}
                      </bdi>
                    </span>
                    <span className="text-ink-muted">{loc.hours ?? t.detail.hoursUnknown}</span>
                    <a
                      className="no-print flex min-h-11 items-center justify-self-start text-primary-strong underline underline-offset-4"
                      href={`https://www.openstreetmap.org/search?query=${encodeURIComponent(`${loc.address}, ${loc.city}, IL`)}`}
                      rel="noopener noreferrer"
                      target="_blank"
                    >
                      {t.detail.directions}
                    </a>
                  </li>
                ))}
              </ol>
              <p className="text-sm text-ink-muted">{t.detail.locationNote}</p>
              <OfficeMap
                points={r.locations.flatMap((loc, i) =>
                  loc.latitude != null && loc.longitude != null
                    ? [{ lat: loc.latitude, lon: loc.longitude, label: loc.label ?? loc.city, n: i + 1 }]
                    : [],
                )}
                locale={locale}
                note={null}
              />
            </Section>
          )}

          <Section id="sources" title={t.detail.sources}>
            <p>{provenance(r, t, locale)}</p>
            <ul className="grid gap-3">
              {r.sources.map((s, i) => (
                <li key={i} className="grid gap-2 rounded-md border border-line bg-canvas/60 p-4">
                  <p className="font-medium">{s.publisher}</p>
                  {s.retrieved_at && (
                    <p className="text-sm text-ink-muted">
                      {t.detail.sourceRetrieved(formatDate(s.retrieved_at, locale))}
                    </p>
                  )}
                  {s.excerpt && (
                    <figure className="grid gap-1">
                      <figcaption className="text-sm font-medium">{t.detail.excerpt}</figcaption>
                      <blockquote lang="en" dir="auto" className="border-s-4 border-primary/40 ps-3 italic">
                        {s.excerpt}
                      </blockquote>
                    </figure>
                  )}
                  <a
                    href={s.url}
                    rel="noopener noreferrer"
                    target="_blank"
                    className="flex min-h-11 items-center justify-self-start text-primary-strong underline underline-offset-4"
                  >
                    {t.detail.openSource}
                  </a>
                </li>
              ))}
            </ul>
          </Section>

          <details className="no-print card group/d p-5">
            <summary className="min-h-11 cursor-pointer content-center font-medium text-primary-strong">
              {t.detail.reportProblem}
            </summary>
            <div className="mt-3">
              <CorrectionForm slug={r.slug} locale={locale} />
            </div>
          </details>
        </div>

        <aside className="sticky top-24 hidden lg:block">{contact("side")}</aside>
      </div>
    </div>
  );
}

function Section({ id, title, children }: { id: string; title: string; children: React.ReactNode }) {
  return (
    <section aria-labelledby={id} className="card grid gap-4 p-5 sm:p-6">
      <h2 id={id} className="text-xl font-semibold">
        {title}
      </h2>
      {children}
    </section>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-0.5 py-3 first:pt-0 last:pb-0 sm:grid-cols-[11rem_1fr] sm:gap-4">
      <dt className="font-medium text-ink-muted">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function Unknown({ children }: { children: React.ReactNode }) {
  return <span className="text-ink-muted italic">{children}</span>;
}

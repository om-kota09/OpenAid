import Link from "next/link";

import { countyLabel, formatList, formatMiles, languageName, type Locale } from "@/i18n";
import type { Dictionary } from "@/i18n/en";
import type { ResultCard } from "@/lib/api";
import { telHref } from "@/lib/phone";

import { ArrowIcon, CategoryIcon, CheckIcon, DoorIcon, LanguageIcon, PinIcon, RouteIcon } from "./Icons";
import { FeeBadge, checkedLabel, reasonText } from "./labels";

/** One known fact: an icon, a label for screen readers, the value. */
function Fact({ term, icon, children }: { term: string; icon: React.ReactNode; children: React.ReactNode }) {
  return (
    <li className="flex min-w-0 items-start gap-1.5">
      <span aria-hidden="true" className="mt-[0.3rem] shrink-0 text-ink-muted">
        {icon}
      </span>
      <span className="min-w-0">
        <span className="sr-only">{term}: </span>
        {children}
      </span>
    </li>
  );
}

export function ResultCardView({
  card,
  locale,
  t,
  mapNumber,
}: {
  card: ResultCard;
  locale: Locale;
  t: Dictionary;
  /** The number on this service's office markers when the page's map is shown. */
  mapNumber?: number;
}) {
  const headingId = `r-${card.id}`;
  const category = card.categories[0];
  // Spanish readers get the provider's own Spanish text when it publishes one; never a machine translation.
  const spanish = locale === "es" && !!card.summary_es;
  const summary = spanish ? card.summary_es : card.summary;
  // Missing details are named once, together, rather than as a row of italic "not listed" lines.
  const missing = [
    !card.languages && t.results.missing.languages,
    !card.coverage && t.results.missing.area,
    !card.delivery_modes && t.results.missing.modes,
  ].filter((x): x is string => !!x);

  return (
    <article
      aria-labelledby={headingId}
      className="card group/card grid gap-3 p-5 transition-[border-color,box-shadow] duration-200 hover:border-line-strong hover:shadow-[var(--shadow-raised)] sm:p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
        {category ? (
          <span className="inline-flex items-center gap-1.5 text-sm font-medium text-primary-strong">
            <CategoryIcon category={category} className="size-4" />
            {t.categories[category]}
          </span>
        ) : (
          <span />
        )}
        <FeeBadge fee={card.fee_status} t={t} />
      </div>

      <div className="flex min-w-0 items-start gap-3">
        {mapNumber !== undefined && (
          <span
            aria-hidden="true"
            className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full bg-primary-strong text-sm font-bold text-white"
          >
            {mapNumber}
          </span>
        )}
        <div className="grid min-w-0 flex-1 gap-0.5">
          <h3 id={headingId} lang="en" dir="auto" className="text-lg leading-snug font-semibold text-ink">
            <Link
              href={`/${locale}/resources/${card.slug}`}
              className="underline decoration-transparent underline-offset-4 transition-colors duration-150 hover:text-primary-strong hover:decoration-primary-strong"
            >
              {card.name}
            </Link>
          </h3>
          <p lang="en" dir="auto" className="text-[0.95rem] text-ink-muted">
            {card.organization}
          </p>
        </div>
      </div>

      {summary && (
        <p lang={spanish ? "es" : "en"} dir="auto" className="line-clamp-2 text-ink">
          {summary}
        </p>
      )}

      <ul className="flex flex-wrap gap-x-5 gap-y-1.5 text-[0.95rem] text-ink">
        {card.languages && (
          <Fact term={t.results.language} icon={<LanguageIcon />}>
            {formatList(
              card.languages.map((l) => languageName(l, locale)),
              locale,
            )}
          </Fact>
        )}
        {card.coverage && (
          <Fact term={t.results.area} icon={<PinIcon />}>
            {formatList(
              card.coverage.map((c) => countyLabel(c, locale)),
              locale,
            )}
          </Fact>
        )}
        {card.delivery_modes && (
          <Fact term={t.results.mode} icon={<DoorIcon />}>
            {card.delivery_modes.map((m) => t.modes[m]).join(" · ")}
          </Fact>
        )}
        {card.distance_miles != null && (
          <Fact term={t.results.sortNearest} icon={<RouteIcon />}>
            {t.results.distance(formatMiles(card.distance_miles, locale))}
          </Fact>
        )}
      </ul>
      {missing.length > 0 && (
        <p className="text-sm text-ink-muted italic">{t.results.notListed(formatList(missing, locale))}</p>
      )}

      {card.reasons.length > 0 && (
        <div className="grid gap-1.5">
          <p className="sr-only">{t.results.whyShown}</p>
          <ul className="flex flex-wrap gap-1.5 text-sm">
            {card.reasons.map((r, i) => {
              const unknown = r.code.endsWith("_unknown");
              return (
                <li
                  key={i}
                  className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 ${
                    unknown ? "bg-caution-soft text-caution" : "bg-primary-tint text-primary-strong"
                  }`}
                >
                  {unknown ? (
                    <span aria-hidden="true" className="font-bold">
                      ?
                    </span>
                  ) : (
                    <CheckIcon className="size-3.5" />
                  )}
                  {reasonText(r, t, locale)}
                </li>
              );
            })}
          </ul>
        </div>
      )}

      <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-3 border-t border-line pt-4">
        {card.phone && (
          <a
            href={telHref(card.phone)}
            className="press inline-flex min-h-11 items-center gap-x-1.5 whitespace-nowrap rounded-md bg-primary px-4 font-semibold text-white shadow-sm hover:bg-primary-strong"
          >
            {t.detail.call("")} <bdi dir="ltr">{card.phone}</bdi>
          </a>
        )}
        <Link
          href={`/${locale}/resources/${card.slug}`}
          aria-describedby={headingId}
          className="group inline-flex min-h-11 items-center gap-1.5 font-semibold text-primary-strong"
        >
          {t.results.viewDetails}
          <ArrowIcon className="size-4 transition-transform duration-200 group-hover:translate-x-0.5 rtl:group-hover:-translate-x-0.5" />
        </Link>
        <span className="ms-auto text-sm text-ink-muted">{checkedLabel(card, t, locale)}</span>
      </div>
    </article>
  );
}

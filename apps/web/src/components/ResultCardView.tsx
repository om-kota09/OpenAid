import Link from "next/link";

import { countyLabel, formatList, formatMiles, languageName, type Locale } from "@/i18n";
import type { Dictionary } from "@/i18n/en";
import type { ResultCard } from "@/lib/api";

import { FeeBadge, checkedLabel, reasonText } from "./labels";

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
  return (
    <article
      aria-labelledby={headingId}
      className="grid gap-3 rounded-[var(--radius-card)] border border-line bg-surface p-4 sm:p-5"
    >
      <div className="grid gap-0.5">
        {mapNumber !== undefined && (
          <span
            aria-hidden="true"
            className="flex size-6 items-center justify-center rounded-full bg-primary-strong text-xs font-bold text-white"
          >
            {mapNumber}
          </span>
        )}
        <h3 id={headingId} lang="en" dir="auto" className="text-lg font-semibold leading-snug">
          <Link
            href={`/${locale}/resources/${card.slug}`}
            className="text-primary-strong underline-offset-4 hover:underline"
          >
            {card.name}
          </Link>
        </h3>
        <p lang="en" dir="auto" className="text-ink-muted">
          {card.organization}
        </p>
      </div>
      <dl className="grid gap-x-6 gap-y-2 text-[0.95rem] sm:grid-cols-2">
        <div className="flex flex-wrap items-center gap-2">
          <dt className="sr-only">{t.results.fee}</dt>
          <dd>
            <FeeBadge fee={card.fee_status} t={t} />
          </dd>
        </div>
        <div>
          <dt className="sr-only">{t.results.language}</dt>
          <dd>
            {card.languages ? (
              formatList(
                card.languages.map((l) => languageName(l, locale)),
                locale,
              )
            ) : (
              <span className="italic text-ink-muted">{t.results.languagesUnknown}</span>
            )}
          </dd>
        </div>
        <div>
          <dt className="sr-only">{t.results.area}</dt>
          <dd>
            {card.coverage ? (
              formatList(
                card.coverage.map((c) => countyLabel(c, locale)),
                locale,
              )
            ) : (
              <span className="italic text-ink-muted">{t.results.coverageUnknown}</span>
            )}
          </dd>
        </div>
        <div>
          <dt className="sr-only">{t.results.mode}</dt>
          <dd>
            {card.delivery_modes ? (
              card.delivery_modes.map((m) => t.modes[m]).join(" · ")
            ) : (
              <span className="italic text-ink-muted">{t.detail.modesUnknown}</span>
            )}
          </dd>
        </div>
      </dl>
      {card.distance_miles != null && (
        <p className="text-[0.95rem]">{t.results.distance(formatMiles(card.distance_miles, locale))}</p>
      )}
      {card.reasons.length > 0 && (
        <div className="rounded-md bg-canvas px-3 py-2">
          <p className="text-sm font-semibold">{t.results.whyShown}</p>
          <ul className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm">
            {card.reasons.map((r, i) => (
              <li key={i} className={r.code.endsWith("_unknown") ? "text-caution" : "text-ink"}>
                <span aria-hidden="true">{r.code.endsWith("_unknown") ? "? " : "✓ "}</span>
                {reasonText(r, t, locale)}
              </li>
            ))}
          </ul>
        </div>
      )}
      <p className="text-sm text-ink-muted">{checkedLabel(card, t, locale)}</p>
    </article>
  );
}

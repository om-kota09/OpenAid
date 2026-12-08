import Link from "next/link";

import { countyLabel, formatList, formatMiles, languageName, type Locale } from "@/i18n";
import type { Dictionary } from "@/i18n/en";
import type { ResultCard } from "@/lib/api";

import { CheckIcon, ClockIcon, DoorIcon, LanguageIcon, PinIcon, RouteIcon } from "./Icons";
import { FeeBadge, checkedLabel, reasonText } from "./labels";

function Fact({ term, icon, children }: { term: string; icon: React.ReactNode; children: React.ReactNode }) {
  return (
    <div>
      <dt className="sr-only">{term}</dt>
      <dd className="flex min-w-0 items-start gap-2">
        <span className="mt-[0.3rem] text-ink-muted">{icon}</span>
        <span className="min-w-0">{children}</span>
      </dd>
    </div>
  );
}

function Unknown({ children }: { children: React.ReactNode }) {
  return <span className="italic text-ink-muted">{children}</span>;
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
  return (
    <article aria-labelledby={headingId} className="card grid gap-4 p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        {/* Keeps at least 15rem for the name; on narrow cards the fee badge wraps below it. */}
        <div className="flex min-w-0 flex-[1_1_15rem] items-start gap-3">
          {mapNumber !== undefined && (
            <span
              aria-hidden="true"
              className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full bg-primary-strong text-sm font-bold text-white"
            >
              {mapNumber}
            </span>
          )}
          <div className="grid min-w-0 gap-0.5">
            <h3 id={headingId} lang="en" dir="auto" className="text-lg leading-snug font-semibold">
              <Link
                href={`/${locale}/resources/${card.slug}`}
                className="text-primary-strong underline decoration-primary/0 underline-offset-4 hover:decoration-primary-strong"
              >
                {card.name}
              </Link>
            </h3>
            <p lang="en" dir="auto" className="text-ink-muted">
              {card.organization}
            </p>
          </div>
        </div>
        <FeeBadge fee={card.fee_status} t={t} />
      </div>

      <dl className="grid gap-x-6 gap-y-2 text-[0.95rem] sm:grid-cols-2">
        <Fact term={t.results.language} icon={<LanguageIcon />}>
          {card.languages ? (
            formatList(
              card.languages.map((l) => languageName(l, locale)),
              locale,
            )
          ) : (
            <Unknown>{t.results.languagesUnknown}</Unknown>
          )}
        </Fact>
        <Fact term={t.results.area} icon={<PinIcon />}>
          {card.coverage ? (
            formatList(
              card.coverage.map((c) => countyLabel(c, locale)),
              locale,
            )
          ) : (
            <Unknown>{t.results.coverageUnknown}</Unknown>
          )}
        </Fact>
        <Fact term={t.results.mode} icon={<DoorIcon />}>
          {card.delivery_modes ? (
            card.delivery_modes.map((m) => t.modes[m]).join(" · ")
          ) : (
            <Unknown>{t.detail.modesUnknown}</Unknown>
          )}
        </Fact>
      </dl>
      {card.distance_miles != null && (
        <p className="-mt-1 flex items-center gap-2 text-[0.95rem]">
          <RouteIcon className="size-4 text-ink-muted" />
          {t.results.distance(formatMiles(card.distance_miles, locale))}
        </p>
      )}

      {card.reasons.length > 0 && (
        <div className="grid gap-2 border-t border-line pt-4">
          <p className="text-sm font-semibold">{t.results.whyShown}</p>
          <ul className="flex flex-wrap gap-2 text-sm">
            {card.reasons.map((r, i) => {
              const unknown = r.code.endsWith("_unknown");
              return (
                <li
                  key={i}
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 ${
                    unknown ? "border-[#e8d3a3] bg-caution-soft text-caution" : "border-line bg-canvas text-ink"
                  }`}
                >
                  {unknown ? (
                    <span aria-hidden="true" className="font-bold">
                      ?
                    </span>
                  ) : (
                    <CheckIcon className="size-3.5 text-primary-strong" />
                  )}
                  {reasonText(r, t, locale)}
                </li>
              );
            })}
          </ul>
        </div>
      )}

      <p className="flex items-center gap-1.5 text-sm text-ink-muted">
        <ClockIcon className="size-4" />
        {checkedLabel(card, t, locale)}
      </p>
    </article>
  );
}

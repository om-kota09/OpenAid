import Link from "next/link";

import { formatDate, type Locale } from "@/i18n";
import { getInfo, INFO_UPDATED, SOURCE_URL } from "@/i18n/info";

export type InfoKind = "about" | "privacy" | "terms";

/** About, privacy and terms: plain sections of text, plus links between the three pages. */
export function InfoPageView({ locale, kind }: { locale: Locale; kind: InfoKind }) {
  const info = getInfo(locale);
  const page = info[kind];
  return (
    <article className="mx-auto grid max-w-3xl gap-8 px-4 py-10">
      <header className="grid gap-3">
        <h1 className="text-3xl font-bold tracking-tight">{page.title}</h1>
        <p className="text-lg">{page.intro}</p>
        <p className="text-sm text-ink-muted">
          {info.updated}: <time dateTime={INFO_UPDATED}>{formatDate(`${INFO_UPDATED}T12:00:00Z`, locale)}</time>
        </p>
      </header>
      {page.sections.map((section) => (
        <section key={section.heading} className="grid gap-2">
          <h2 className="text-xl font-semibold">{section.heading}</h2>
          {section.body.map((paragraph) => (
            <p key={paragraph}>{paragraph}</p>
          ))}
        </section>
      ))}
      <nav aria-label={info.links.label} className="flex flex-wrap gap-x-6 gap-y-2 border-t border-line pt-6">
        {(["about", "privacy", "terms"] as const)
          .filter((k) => k !== kind)
          .map((k) => (
            <Link
              key={k}
              href={`/${locale}/${k}`}
              className="flex min-h-11 items-center font-medium text-primary-strong underline underline-offset-4"
            >
              {info.links[k]}
            </Link>
          ))}
        <a
          href={SOURCE_URL}
          className="flex min-h-11 items-center font-medium text-primary-strong underline underline-offset-4"
        >
          {info.links.source}
        </a>
      </nav>
    </article>
  );
}

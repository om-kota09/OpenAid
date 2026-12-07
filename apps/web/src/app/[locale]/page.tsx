import Link from "next/link";

import { SearchForm } from "@/components/SearchForm";
import { getDictionary, isLocale } from "@/i18n";
import { CATEGORIES } from "@/lib/filters";
import { notFound } from "next/navigation";

export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const t = getDictionary(locale);

  return (
    <div className="mx-auto grid max-w-6xl gap-10 px-4 py-10 sm:py-14">
      <section aria-labelledby="headline" className="grid gap-4">
        <h1 id="headline" className="max-w-3xl text-3xl font-bold leading-tight sm:text-4xl">
          {t.home.headline}
        </h1>
        <p className="max-w-2xl text-lg text-ink-muted">{t.home.sub}</p>
        <SearchForm locale={locale} />
        <p className="flex flex-wrap items-center gap-x-2">
          <span>{t.home.guidedPrompt}</span>
          <Link
            href={`/${locale}/get-help`}
            className="flex min-h-11 items-center font-semibold text-primary-strong underline underline-offset-4"
          >
            {t.home.guidedCta}
          </Link>
        </p>
      </section>

      <section aria-labelledby="topics" className="grid gap-4">
        <h2 id="topics" className="text-xl font-semibold">
          {t.home.categoriesHeading}
        </h2>
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {CATEGORIES.map((c) => (
            <li key={c}>
              <Link
                href={`/${locale}/resources?category=${c}`}
                className="flex h-full min-h-11 flex-col gap-1 rounded-[var(--radius-card)] border border-line bg-surface p-4 hover:border-primary hover:bg-primary-soft"
              >
                <span className="font-semibold text-primary-strong">{t.categories[c]}</span>
                <span className="text-sm text-ink-muted">{t.categoryHints[c]}</span>
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="coverage" className="grid max-w-3xl gap-2">
        <h2 id="coverage" className="text-xl font-semibold">
          {t.home.coverageHeading}
        </h2>
        <p>{t.home.coverageBody}</p>
        <p className="text-ink-muted">{t.home.sourcesBody}</p>
      </section>
    </div>
  );
}

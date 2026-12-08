import Link from "next/link";
import { notFound } from "next/navigation";

import { ArrowIcon, CategoryIcon, ChatIcon, CheckIcon, ListIcon, PinIcon, SearchIcon } from "@/components/Icons";
import { SearchForm } from "@/components/SearchForm";
import { getDictionary, isLocale } from "@/i18n";
import { CATEGORIES } from "@/lib/filters";

export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const t = getDictionary(locale);

  const ways = [
    { href: `/${locale}/resources`, title: t.common.nav.findHelp, body: t.home.ways.search, Icon: SearchIcon },
    { href: `/${locale}/get-help`, title: t.common.nav.getPlan, body: t.home.ways.plan, Icon: ListIcon },
    { href: `/${locale}/ask`, title: t.common.nav.ask, body: t.home.ways.ask, Icon: ChatIcon },
  ];

  return (
    <>
      <section aria-labelledby="headline" className="border-b border-line bg-primary-tint">
        <div className="mx-auto grid max-w-6xl gap-6 px-4 pt-12 pb-10 sm:pt-16 sm:pb-14">
          <div className="grid max-w-3xl gap-4">
            <p className="enter flex items-center gap-1.5 eyebrow">
              <PinIcon />
              {t.home.eyebrow}
            </p>
            <h1
              id="headline"
              className="enter enter-2 text-[clamp(2rem,1.5rem+2.2vw,3.25rem)] leading-[1.08] font-bold text-ink"
            >
              {t.home.headline}
            </h1>
            <p className="enter enter-3 max-w-2xl text-lg text-ink-muted">{t.home.sub}</p>
          </div>
          <div className="enter enter-3">
            <SearchForm locale={locale} />
          </div>
          <p className="flex flex-wrap items-center gap-x-2 text-ink-muted">
            <span>{t.home.guidedPrompt}</span>
            <Link
              href={`/${locale}/get-help`}
              className="group inline-flex min-h-11 items-center gap-1.5 font-semibold text-primary-strong underline decoration-primary/30 underline-offset-4 hover:decoration-primary-strong"
            >
              {t.home.guidedCta}
              <ArrowIcon className="size-4 transition-transform duration-200 group-hover:translate-x-0.5 rtl:group-hover:-translate-x-0.5" />
            </Link>
          </p>
        </div>
      </section>

      <div className="mx-auto grid max-w-6xl gap-14 px-4 py-12 sm:py-16">
        <section aria-labelledby="ways" className="grid gap-5">
          <h2 id="ways" className="text-2xl font-bold">
            {t.home.ways.heading}
          </h2>
          <ul className="grid gap-4 md:grid-cols-3">
            {ways.map(({ href, title, body, Icon }) => (
              <li key={href}>
                <Link href={href} className="card card-link group flex h-full flex-col gap-3 p-5">
                  <span className="flex size-10 items-center justify-center rounded-md bg-primary-soft text-primary-strong">
                    <Icon className="size-5" />
                  </span>
                  <span className="flex items-center gap-1.5 text-lg font-semibold text-ink group-hover:text-primary-strong">
                    {title}
                    <ArrowIcon className="size-4 opacity-0 transition-opacity duration-150 group-hover:opacity-100" />
                  </span>
                  <span className="text-ink-muted">{body}</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="topics" className="grid gap-5">
          <h2 id="topics" className="text-2xl font-bold">
            {t.home.categoriesHeading}
          </h2>
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {CATEGORIES.map((c) => (
              <li key={c}>
                <Link
                  href={`/${locale}/resources?category=${c}`}
                  className="card card-link group flex h-full min-h-11 items-start gap-3 p-4"
                >
                  <span className="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-md bg-canvas text-primary-strong transition-colors duration-150 group-hover:bg-primary-soft">
                    <CategoryIcon category={c} className="size-5" />
                  </span>
                  <span className="grid gap-0.5">
                    <span className="font-semibold text-ink group-hover:text-primary-strong">{t.categories[c]}</span>
                    <span className="text-sm text-ink-muted">{t.categoryHints[c]}</span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="coverage" className="card grid gap-6 p-6 sm:p-8 md:grid-cols-[1fr_1.4fr] md:gap-10">
          <h2 id="coverage" className="text-2xl font-bold">
            {t.home.coverageHeading}
          </h2>
          <ul className="grid gap-4">
            {[t.home.coverageBody, t.home.sourcesBody].map((line) => (
              <li key={line} className="flex gap-3">
                <span className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full bg-primary-soft text-primary-strong">
                  <CheckIcon className="size-3.5" />
                </span>
                <p>{line}</p>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </>
  );
}

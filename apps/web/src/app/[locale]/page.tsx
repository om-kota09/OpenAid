import Link from "next/link";
import { notFound } from "next/navigation";

import { ArrowIcon, CategoryIcon, ChatIcon, CheckIcon, ListIcon, PinIcon } from "@/components/Icons";
import { SearchForm } from "@/components/SearchForm";
import { getDictionary, isLocale } from "@/i18n";
import { CATEGORIES } from "@/lib/filters";

export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const t = getDictionary(locale);

  const otherWays = [
    { href: `/${locale}/get-help`, title: t.home.guidedCta, body: t.home.ways.plan, Icon: ListIcon },
    { href: `/${locale}/ask`, title: t.home.askCta, body: t.home.ways.ask, Icon: ChatIcon },
  ];

  return (
    <>
      {/* One job on the first screen: say what you need and where. */}
      <section aria-labelledby="headline" className="hero-band border-b border-line">
        <div className="mx-auto grid max-w-6xl gap-7 px-4 pt-12 pb-12 sm:pt-20 sm:pb-16">
          <div className="grid max-w-3xl gap-4">
            <p className="enter flex items-center gap-1.5 eyebrow">
              <PinIcon />
              {t.home.eyebrow}
            </p>
            <h1
              id="headline"
              className="enter enter-2 text-[clamp(2.1rem,1.5rem+2.6vw,3.5rem)] leading-[1.05] font-bold text-ink"
            >
              {t.home.headline}
            </h1>
            <p className="enter enter-3 max-w-2xl text-lg text-ink-muted sm:text-xl">{t.home.sub}</p>
          </div>
          <div className="enter enter-3">
            <SearchForm locale={locale} />
          </div>
        </div>
      </section>

      <div className="mx-auto grid max-w-6xl gap-16 px-4 py-14 sm:py-20">
        <section aria-labelledby="topics" className="grid gap-6">
          <h2 id="topics" className="text-2xl font-bold sm:text-[1.75rem]">
            {t.home.categoriesHeading}
          </h2>
          <ul className="grid grid-cols-1 gap-3 min-[420px]:grid-cols-2 lg:grid-cols-4">
            {CATEGORIES.map((c) => (
              <li key={c}>
                <Link
                  href={`/${locale}/resources?category=${c}`}
                  className="card card-link group flex h-full min-h-11 items-center gap-4 p-4 sm:flex-col sm:items-start sm:gap-3 sm:p-5"
                >
                  <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-primary-soft text-primary-strong transition-colors duration-150 group-hover:bg-primary group-hover:text-white">
                    <CategoryIcon category={c} className="size-5" />
                  </span>
                  <span className="grid gap-1">
                    <span className="font-semibold leading-snug text-ink group-hover:text-primary-strong">
                      {t.categories[c]}
                    </span>
                    <span className="text-sm text-ink-muted">{t.categoryHints[c]}</span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="other-ways" className="grid gap-6">
          <h2 id="other-ways" className="text-2xl font-bold sm:text-[1.75rem]">
            {t.home.ways.heading}
          </h2>
          <ul className="grid gap-4 md:grid-cols-2">
            {otherWays.map(({ href, title, body, Icon }) => (
              <li key={href}>
                <Link
                  href={href}
                  className="card card-link group flex h-full items-start gap-4 p-6"
                >
                  <span className="flex size-11 shrink-0 items-center justify-center rounded-full bg-primary-soft text-primary-strong">
                    <Icon className="size-5" />
                  </span>
                  <span className="grid gap-1.5">
                    <span className="flex items-center gap-1.5 text-lg font-semibold text-ink group-hover:text-primary-strong">
                      {title}
                      <ArrowIcon className="size-4 transition-transform duration-200 group-hover:translate-x-0.5 rtl:group-hover:-translate-x-0.5" />
                    </span>
                    <span className="text-ink-muted">{body}</span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="coverage" className="grid gap-6 border-t border-line pt-14 md:grid-cols-[1fr_1.6fr] md:gap-12">
          <h2 id="coverage" className="text-2xl font-bold sm:text-[1.75rem]">
            {t.home.coverageHeading}
          </h2>
          <ul className="grid gap-5">
            {[t.home.privacyPoint, t.home.coverageBody, t.home.sourcesBody].map((line) => (
              <li key={line} className="flex gap-3">
                <span className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full bg-primary text-white">
                  <CheckIcon className="size-3.5" />
                </span>
                <p className="text-ink">{line}</p>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </>
  );
}

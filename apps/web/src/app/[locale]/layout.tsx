import type { Metadata, Viewport } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import "../globals.css";
import { LanguageSwitcher } from "@/components/LanguageSwitcher";
import { api } from "@/lib/api";
import { getDictionary, isLocale, localeDir, previewLocales, type Locale } from "@/i18n";
import { getInfo } from "@/i18n/info";

// The demo banner depends on the API mode at request time, so pages render dynamically.
export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  if (!isLocale(locale)) return {};
  const t = getDictionary(locale);
  return { title: { default: t.meta.title, template: `%s · ${t.meta.title}` }, description: t.meta.description };
}

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

async function siteFlags(): Promise<{ demo: boolean; accounts: boolean }> {
  try {
    const caps = await api.capabilities();
    return { demo: caps.mode === "demo", accounts: caps.accounts };
  } catch {
    // If the API is unreachable we cannot prove the data is real; keep the warning visible.
    return { demo: true, accounts: false };
  }
}

export default async function LocaleLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale: raw } = await params;
  if (!isLocale(raw)) notFound();
  const locale: Locale = raw;
  const t = getDictionary(locale);
  const info = getInfo(locale);
  const { demo, accounts } = await siteFlags();

  return (
    <html lang={locale} dir={localeDir(locale)}>
      <body className="min-h-screen flex flex-col">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:start-2 focus:top-2 focus:z-50 focus:rounded-md focus:bg-surface focus:px-4 focus:py-2"
        >
          {t.common.skip}
        </a>
        {demo && (
          <div
            role="note"
            className="bg-caution-soft text-caution border-b border-[#e8d3a3] px-4 py-2 text-sm font-medium"
          >
            <div className="mx-auto max-w-6xl">{t.common.demoBanner}</div>
          </div>
        )}
        <header className="border-b border-line bg-surface">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
            <Link
              href={`/${locale}`}
              className="flex min-h-11 items-center text-xl font-bold tracking-tight text-primary-strong"
              aria-label={t.common.nav.home}
            >
              OpenAid
            </Link>
            <nav aria-label={t.common.nav.label} className="flex flex-wrap items-center gap-1 sm:gap-2">
              {[
                [`/${locale}/resources`, t.common.nav.findHelp],
                [`/${locale}/get-help`, t.common.nav.getPlan],
                [`/${locale}/ask`, t.common.nav.ask],
                [`/${locale}/plan`, t.common.nav.myPlan],
                ...(accounts ? [[`/${locale}/account`, t.common.nav.account]] : []),
              ].map(([href, label]) => (
                <Link
                  key={href}
                  href={href}
                  className="flex min-h-11 items-center rounded-md px-3 font-medium hover:bg-primary-soft"
                >
                  {label}
                </Link>
              ))}
              <LanguageSwitcher locale={locale} label={t.common.language} />
            </nav>
          </div>
        </header>
        {previewLocales.includes(locale) && (
          <div role="note" className="border-b border-line bg-surface px-4 py-2 text-sm text-ink-muted">
            <div className="mx-auto max-w-6xl">{t.common.translationNote}</div>
          </div>
        )}
        <main id="main" tabIndex={-1} className="flex-1 focus:outline-none">
          {children}
        </main>
        <footer className="border-t border-line bg-surface">
          <div className="mx-auto grid max-w-6xl gap-1 px-4 py-6 text-sm text-ink-muted">
            <p>{t.common.footer}</p>
            <nav aria-label={info.links.label} className="flex flex-wrap gap-x-4">
              {(["about", "privacy", "terms"] as const).map((k) => (
                <Link key={k} href={`/${locale}/${k}`} className="inline-flex min-h-11 items-center underline">
                  {info.links[k]}
                </Link>
              ))}
            </nav>
            {!previewLocales.includes(locale) && t.common.translationNote && <p>{t.common.translationNote}</p>}
            {accounts && (
              <p lang="en">
                <Link href={`/${locale}/sign-in`} className="underline">
                  Staff sign in
                </Link>
              </p>
            )}
          </div>
        </footer>
      </body>
    </html>
  );
}

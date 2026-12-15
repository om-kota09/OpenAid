import type { Metadata, Viewport } from "next";
import { Noto_Sans_Arabic, Public_Sans } from "next/font/google";
import Link from "next/link";
import { notFound } from "next/navigation";

import "../globals.css";
import { AccountLink } from "@/components/AccountLink";
import { LanguageSwitcher } from "@/components/LanguageSwitcher";
import { Logo } from "@/components/Logo";
import { SiteNav } from "@/components/SiteNav";
import { api } from "@/lib/api";
import { getDictionary, isLocale, localeDir, previewLocales, type Locale } from "@/i18n";
import { SOURCE_URL, getInfo } from "@/i18n/info";

// Fonts are downloaded at build time and served from this site (font-src 'self').
const publicSans = Public_Sans({ subsets: ["latin", "latin-ext"], variable: "--font-public", display: "swap" });
const notoArabic = Noto_Sans_Arabic({
  subsets: ["arabic"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-arabic",
  display: "swap",
});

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

  const navLinks: [string, string][] = [
    [`/${locale}/resources`, t.common.nav.findHelp],
    [`/${locale}/get-help`, t.common.nav.getPlan],
    [`/${locale}/ask`, t.common.nav.ask],
    [`/${locale}/plan`, t.common.nav.myPlan],
  ];

  return (
    <html lang={locale} dir={localeDir(locale)} className={`${publicSans.variable} ${notoArabic.variable}`}>
      <body className="flex min-h-screen flex-col">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:start-2 focus:top-2 focus:z-50 focus:rounded-md focus:bg-surface focus:px-4 focus:py-2"
        >
          {t.common.skip}
        </a>
        {/* Demo data, or the real dataset of a personal project: either way, say so on every page. */}
        <div
          role="note"
          className="border-b border-[#e8d3a3] bg-caution-soft px-4 py-2 text-sm font-medium text-caution"
        >
          <div className="mx-auto flex max-w-6xl items-start gap-2">
            <svg aria-hidden="true" viewBox="0 0 20 20" className="mt-0.5 size-4 shrink-0" fill="currentColor">
              <path d="M10 2a8 8 0 1 0 0 16 8 8 0 0 0 0-16Zm0 4a1 1 0 0 1 1 1v3.5a1 1 0 1 1-2 0V7a1 1 0 0 1 1-1Zm0 8.25a1.1 1.1 0 1 1 0-2.2 1.1 1.1 0 0 1 0 2.2Z" />
            </svg>
            <span>{demo ? t.common.demoBanner : t.common.projectNotice}</span>
          </div>
        </div>
        <header className="sticky top-0 z-30 border-b border-line bg-surface/90 backdrop-blur supports-[backdrop-filter]:bg-surface/80">
          <div className="mx-auto grid max-w-6xl grid-cols-[1fr_auto] items-center gap-x-3 px-4 py-2 md:grid-cols-[auto_1fr_auto] md:gap-x-6">
            <Link
              href={`/${locale}`}
              className="flex min-h-11 items-center gap-2 justify-self-start rounded-md text-lg font-bold tracking-tight text-ink"
              aria-label={t.common.nav.home}
            >
              <Logo />
              <span lang="en">OpenAid</span>
            </Link>
            <div className="col-span-2 row-start-2 border-t border-line pt-1 md:col-span-1 md:row-start-1 md:col-start-2 md:border-0 md:pt-0">
              <SiteNav label={t.common.nav.label} links={navLinks} />
            </div>
            <div className="col-start-2 row-start-1 flex items-center gap-1.5 md:col-start-3">
              {accounts && <AccountLink locale={locale} label={t.common.nav.account} />}
              <LanguageSwitcher locale={locale} label={t.common.language} />
            </div>
          </div>
        </header>
        {previewLocales.includes(locale) && (
          <div role="note" className="border-b border-line bg-primary-tint px-4 py-2 text-sm text-ink-muted">
            <div className="mx-auto max-w-6xl">{t.common.translationNote}</div>
          </div>
        )}
        <main id="main" tabIndex={-1} className="flex-1 focus:outline-none">
          {children}
        </main>
        <footer className="mt-12 border-t border-line bg-surface">
          <div className="mx-auto grid max-w-6xl gap-6 px-4 py-10 text-sm text-ink-muted md:grid-cols-[1.4fr_1fr] md:gap-12">
            <div className="grid content-start gap-3">
              <p className="flex items-center gap-2 text-base font-bold text-ink">
                <Logo />
                <span lang="en">OpenAid</span>
              </p>
              <p className="max-w-md">{t.common.footer}</p>
              {!previewLocales.includes(locale) && t.common.translationNote && <p>{t.common.translationNote}</p>}
            </div>
            <nav aria-label={info.links.label} className="flex flex-wrap content-start gap-x-6 md:justify-end">
              {(["about", "privacy", "terms"] as const).map((k) => (
                <Link
                  key={k}
                  href={`/${locale}/${k}`}
                  className="inline-flex min-h-11 items-center text-ink underline-offset-4 hover:text-primary-strong hover:underline"
                >
                  {info.links[k]}
                </Link>
              ))}
              <a
                href={SOURCE_URL}
                className="inline-flex min-h-11 items-center text-ink underline-offset-4 hover:text-primary-strong hover:underline"
              >
                {info.links.source}
              </a>
              {accounts && (
                <Link
                  href={`/${locale}/sign-in`}
                  lang="en"
                  className="inline-flex min-h-11 items-center text-ink underline-offset-4 hover:text-primary-strong hover:underline"
                >
                  Staff sign in
                </Link>
              )}
            </nav>
          </div>
        </footer>
      </body>
    </html>
  );
}

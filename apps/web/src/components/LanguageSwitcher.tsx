"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { localeNames, locales, type Locale } from "@/i18n";

function Links({ locale, label, query }: { locale: Locale; label: string; query: string }) {
  const pathname = usePathname() ?? `/${locale}`;
  const rest = pathname.split("/").slice(2).join("/");
  return (
    <div role="group" aria-label={label} className="flex items-center gap-1">
      {locales.map((l) => (
        <Link
          key={l}
          href={`/${l}${rest ? `/${rest}` : ""}${query}`}
          lang={l}
          hrefLang={l}
          aria-current={l === locale ? "true" : undefined}
          className={`flex min-h-11 items-center rounded-md px-3 text-sm font-medium ${
            l === locale ? "bg-primary-soft text-primary-strong" : "hover:bg-primary-soft"
          }`}
        >
          {localeNames[l]}
        </Link>
      ))}
    </div>
  );
}

function LinksWithQuery(props: { locale: Locale; label: string }) {
  const search = useSearchParams()?.toString();
  return <Links {...props} query={search ? `?${search}` : ""} />;
}

export function LanguageSwitcher({ locale, label }: { locale: Locale; label: string }) {
  return (
    <Suspense fallback={<Links locale={locale} label={label} query="" />}>
      <LinksWithQuery locale={locale} label={label} />
    </Suspense>
  );
}

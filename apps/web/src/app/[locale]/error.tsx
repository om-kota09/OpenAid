"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect } from "react";

import { defaultLocale, isLocale } from "@/i18n";
import { getInfo } from "@/i18n/info";

/** Shown when a page fails to render. Never displays the error itself, which may hold user input. */
export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  const params = useParams<{ locale?: string }>();
  const locale = isLocale(params.locale) ? params.locale : defaultLocale;
  const t = getInfo(locale).error;

  useEffect(() => {
    // Only the digest: it matches the server log line without repeating any page content.
    if (error.digest) console.error("page error", error.digest);
  }, [error]);

  return (
    <div role="alert" className="mx-auto grid max-w-3xl gap-4 px-4 py-14">
      <h1 className="page-title">{t.title}</h1>
      <p>{t.body}</p>
      <div className="flex flex-wrap gap-3">
        <button
          type="button"
          onClick={reset}
          className="min-h-11 rounded-md bg-primary px-5 font-semibold text-white shadow-sm hover:bg-primary-strong"
        >
          {t.retry}
        </button>
        <Link
          href={`/${locale}`}
          className="flex min-h-11 items-center font-medium text-primary-strong underline underline-offset-4"
        >
          {t.home}
        </Link>
      </div>
    </div>
  );
}

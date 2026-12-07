import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { Results } from "@/components/Results";
import { getDictionary, isLocale } from "@/i18n";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  return isLocale(locale) ? { title: getDictionary(locale).results.title } : {};
}

export default async function ResourcesPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return (
    <Suspense fallback={<p className="mx-auto max-w-6xl px-4 py-8">{getDictionary(locale).common.loading}</p>}>
      <Results locale={locale} />
    </Suspense>
  );
}

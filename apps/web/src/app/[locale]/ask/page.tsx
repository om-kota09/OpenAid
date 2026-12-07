import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { AskView } from "@/components/AskView";
import { getDictionary, isLocale } from "@/i18n";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  return isLocale(locale) ? { title: getDictionary(locale).ask.title } : {};
}

export default async function AskPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return <AskView locale={locale} />;
}

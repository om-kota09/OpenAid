import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { AskView } from "@/components/AskView";
import { getDictionary, isLocale } from "@/i18n";
import { api } from "@/lib/api";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  return isLocale(locale) ? { title: getDictionary(locale).ask.title } : {};
}

export default async function AskPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  // Name the outside AI service, if any, where people type their question.
  let external: string | null = null;
  try {
    external = (await api.capabilities()).assistant_external ?? null;
  } catch {
    external = null;
  }
  return <AskView locale={locale} external={external} />;
}

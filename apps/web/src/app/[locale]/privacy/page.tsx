import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { InfoPageView } from "@/components/InfoPageView";
import { isLocale } from "@/i18n";
import { getInfo } from "@/i18n/info";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  return isLocale(locale) ? { title: getInfo(locale).privacy.title } : {};
}

export default async function PrivacyPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return <InfoPageView locale={locale} kind="privacy" />;
}

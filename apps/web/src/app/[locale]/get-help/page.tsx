import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { Navigator } from "@/components/Navigator";
import { getDictionary, isLocale } from "@/i18n";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  return isLocale(locale) ? { title: getDictionary(locale).navigator.title } : {};
}

export default async function GetHelpPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return <Navigator locale={locale} />;
}

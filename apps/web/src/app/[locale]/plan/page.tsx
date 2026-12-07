import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { PlanView } from "@/components/PlanView";
import { getDictionary, isLocale } from "@/i18n";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  return isLocale(locale) ? { title: getDictionary(locale).plan.title } : {};
}

export default async function PlanPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return <PlanView locale={locale} />;
}

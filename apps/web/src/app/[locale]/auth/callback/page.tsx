import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { AuthCallback } from "@/components/AuthCallback";
import { isLocale } from "@/i18n";

export const metadata: Metadata = { robots: { index: false, follow: false } };

export default async function AuthCallbackPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return <AuthCallback locale={locale} />;
}

import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { SignInForm } from "@/components/editor/SignInForm";
import { isLocale } from "@/i18n";

// Staff pages are English-only for now (D-030) and never indexed.
export const metadata: Metadata = { title: "Staff sign in", robots: { index: false, follow: false } };

export default async function SignInPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return (
    <div lang="en" dir="ltr" className="mx-auto max-w-md px-4 py-10">
      <h1 className="text-2xl font-bold">Staff sign in</h1>
      <div className="mt-6">
        <SignInForm locale={locale} />
      </div>
    </div>
  );
}

import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { CorrectionsQueue } from "@/components/editor/CorrectionsQueue";
import { StaffGate } from "@/components/editor/StaffGate";
import { isLocale } from "@/i18n";

export const metadata: Metadata = { title: "Correction reports", robots: { index: false, follow: false } };

export default async function CorrectionsPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return (
    <div lang="en" dir="ltr">
      <StaffGate locale={locale}>
        <CorrectionsQueue locale={locale} />
      </StaffGate>
    </div>
  );
}

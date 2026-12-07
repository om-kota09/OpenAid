import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { EditorQueue } from "@/components/editor/EditorQueue";
import { StaffGate } from "@/components/editor/StaffGate";
import { isLocale } from "@/i18n";

export const metadata: Metadata = { title: "Records", robots: { index: false, follow: false } };

export default async function EditorPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return (
    <div lang="en" dir="ltr">
      <StaffGate locale={locale}>
        <EditorQueue locale={locale} />
      </StaffGate>
    </div>
  );
}

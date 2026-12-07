import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { EditorRecord } from "@/components/editor/EditorRecord";
import { StaffGate } from "@/components/editor/StaffGate";
import { isLocale } from "@/i18n";

export const metadata: Metadata = { title: "Edit record", robots: { index: false, follow: false } };

export default async function EditorRecordPage({ params }: { params: Promise<{ locale: string; id: string }> }) {
  const { locale, id } = await params;
  const recordId = Number(id);
  if (!isLocale(locale) || !Number.isInteger(recordId) || recordId < 1) notFound();
  return (
    <div lang="en" dir="ltr">
      <StaffGate locale={locale}>
        <EditorRecord id={recordId} locale={locale} />
      </StaffGate>
    </div>
  );
}

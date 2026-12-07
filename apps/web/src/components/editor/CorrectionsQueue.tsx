"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import type { Locale } from "@/i18n";
import { admin, type CorrectionItem } from "@/lib/admin";

import { useStaff } from "./StaffGate";

export function CorrectionsQueue({ locale }: { locale: Locale }) {
  const { call } = useStaff();
  const [rows, setRows] = useState<CorrectionItem[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [done, setDone] = useState<string | null>(null);

  const load = useCallback(() => {
    call((t) => admin.corrections(t, "open"))
      .then(setRows)
      .catch(() => setFailed(true));
  }, [call]);

  useEffect(load, [load]);

  async function settle(item: CorrectionItem, status: "resolved" | "dismissed") {
    try {
      await call((t) => admin.updateCorrection(t, item.id, status));
      setDone(`Report #${item.id} marked ${status}.`);
      load();
    } catch {
      setFailed(true);
    }
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-8">
      <h1 className="text-2xl font-bold">Correction reports</h1>
      <p className="mt-1 text-ink-muted">
        Reports from the public, oldest first. Fix the record first, then mark the report resolved.
      </p>
      {done && (
        <p role="status" className="mt-4 rounded-md bg-primary-soft p-3 text-primary-strong">
          {done}
        </p>
      )}
      {failed && (
        <p role="alert" className="mt-4 rounded-md bg-danger-soft p-3 text-danger">
          Correction reports could not be loaded or updated.
        </p>
      )}
      {!rows && !failed && <p className="mt-4 text-ink-muted">Loading…</p>}
      {rows && rows.length === 0 && <p className="mt-4">No open reports.</p>}
      {rows && rows.length > 0 && (
        <ul className="mt-4 grid gap-3">
          {rows.map((c) => (
            <li key={c.id} className="rounded-[var(--radius-card)] border border-line bg-surface p-4">
              <p className="text-sm text-ink-muted">
                #{c.id} · {new Date(c.created_at).toLocaleString("en-US")} · about <strong>{c.field}</strong>
              </p>
              {/* Public reports are untrusted text: shown as plain text, never as markup. */}
              <p className="mt-2 whitespace-pre-wrap break-words" lang="und" dir="auto">
                {c.message}
              </p>
              <div className="mt-3 flex flex-wrap items-center gap-3">
                <Link href={`/${locale}/editor/${c.service_id}`} className="underline">
                  Open record ({c.service_slug})
                </Link>
                <button
                  type="button"
                  onClick={() => void settle(c, "resolved")}
                  className="min-h-11 rounded-md border border-primary px-4 font-semibold text-primary-strong"
                >
                  Mark resolved
                </button>
                <button
                  type="button"
                  onClick={() => void settle(c, "dismissed")}
                  className="min-h-11 rounded-md border border-line px-4 font-medium"
                >
                  Dismiss
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

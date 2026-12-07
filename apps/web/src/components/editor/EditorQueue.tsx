"use client";

import Link from "next/link";
import { useEffect, useId, useState } from "react";

import type { Locale } from "@/i18n";
import { admin, type AdminService } from "@/lib/admin";

import { useStaff } from "./StaffGate";
import { StateBadge } from "./labels";

const FILTERS = [
  ["", "All records"],
  ["needs_recheck", "Needs recheck"],
  ["unreviewed", "Unreviewed"],
  ["source_checked", "Source checked"],
  ["human_reviewed", "Reviewed by a person"],
] as const;

export function EditorQueue({ locale }: { locale: Locale }) {
  const { call } = useStaff();
  const id = useId();
  const [filter, setFilter] = useState("");
  const [rows, setRows] = useState<AdminService[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setRows(null);
    setFailed(false);
    call((token) => admin.queue(token, filter || undefined))
      .then((r) => !cancelled && setRows(r))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [call, filter]);

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <h1 className="text-2xl font-bold">Records</h1>
      <p className="mt-1 text-ink-muted">
        Records with open correction reports come first, then those needing a recheck.
      </p>
      <div className="mt-4 grid max-w-xs gap-1">
        <label htmlFor={`${id}-filter`} className="font-medium">
          Show
        </label>
        <select
          id={`${id}-filter`}
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="min-h-11 rounded-md border border-[#8a969e] bg-surface px-3"
        >
          {FILTERS.map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>
      {failed && (
        <p role="alert" className="mt-4 rounded-md bg-danger-soft p-3 text-danger">
          Records could not be loaded.
        </p>
      )}
      {!rows && !failed && <p className="mt-4 text-ink-muted">Loading…</p>}
      {rows && (
        <>
          <p className="mt-4 text-sm text-ink-muted" role="status">
            {rows.length} {rows.length === 1 ? "record" : "records"}
          </p>
          <ul className="mt-2 divide-y divide-line rounded-[var(--radius-card)] border border-line bg-surface">
            {rows.map((s) => (
              <li key={s.id} className="grid gap-1 p-4 sm:grid-cols-[1fr_auto] sm:items-center">
                <div className="min-w-0">
                  <Link href={`/${locale}/editor/${s.id}`} className="font-semibold text-primary-strong underline">
                    {s.name}
                  </Link>
                  <p className="text-sm text-ink-muted">
                    {s.organization} · {s.dataset} · version {s.version}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2 text-sm">
                  {s.open_corrections > 0 && (
                    <span className="rounded-full bg-caution-soft px-2 py-0.5 font-medium text-caution">
                      {s.open_corrections} open {s.open_corrections === 1 ? "report" : "reports"}
                    </span>
                  )}
                  <StateBadge value={s.review_state} />
                  <StateBadge value={s.publication_state} />
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

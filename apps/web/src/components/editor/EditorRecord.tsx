"use client";

import Link from "next/link";
import { useCallback, useEffect, useId, useState } from "react";

import type { Locale } from "@/i18n";
import { admin, snapshotDiff, type AdminServiceDetail, type PublicationState, type ServiceChanges } from "@/lib/admin";
import { ApiError } from "@/lib/api";

import { useStaff } from "./StaffGate";
import { StateBadge, stateLabel } from "./labels";

const CATEGORIES = [
  ["legal", "Legal help"],
  ["health", "Health care"],
  ["employment", "Jobs"],
  ["language_learning", "English classes"],
  ["housing", "Housing"],
  ["food", "Food"],
  ["benefits", "Public benefits"],
  ["safety", "Domestic violence help"],
] as const;
const MODES = [
  ["in_person", "In person"],
  ["phone", "By phone"],
  ["online", "Online"],
] as const;
const FEES = [
  ["unknown", "Not listed"],
  ["free", "Free"],
  ["sliding_scale", "Sliding scale"],
  ["fees_vary", "Fees vary"],
  ["paid", "Paid"],
] as const;

type Draft = {
  name: string;
  description: string;
  description_es: string;
  categories: string[];
  delivery_modes: string[];
  fee_status: string;
  fee_details: string;
  eligibility: string;
  what_to_bring: string;
  phone: string;
  email: string;
  url: string;
  synonyms: string;
  areas: string;
  languages: string;
};

type Notice = { tone: "ok" | "error"; text: string } | null;

function str(v: unknown): string {
  return typeof v === "string" ? v : "";
}

function toDraft(d: AdminServiceDetail): Draft {
  const f = d.fields;
  return {
    name: str(f.name),
    description: str(f.description),
    description_es: str(f.description_es),
    categories: (f.categories as string[] | null) ?? [],
    delivery_modes: (f.delivery_modes as string[] | null) ?? [],
    fee_status: str(f.fee_status) || "unknown",
    fee_details: str(f.fee_details),
    eligibility: str(f.eligibility),
    what_to_bring: ((f.what_to_bring as string[] | null) ?? []).join("\n"),
    phone: str(f.phone),
    email: str(f.email),
    url: str(f.url),
    synonyms: str(f.synonyms),
    areas: d.areas.join(", "),
    languages: d.languages.join(", "),
  };
}

function list(text: string, sep: RegExp): string[] {
  return text
    .split(sep)
    .map((s) => s.trim())
    .filter(Boolean);
}

/** Only fields that differ from the loaded record are sent; empty text means "not listed". */
function changesFrom(original: Draft, draft: Draft): ServiceChanges {
  const out: Record<string, unknown> = {};
  const text = [
    "name",
    "description",
    "description_es",
    "fee_details",
    "eligibility",
    "phone",
    "email",
    "url",
    "synonyms",
  ] as const;
  for (const k of text) {
    if (draft[k].trim() !== original[k].trim()) out[k] = draft[k].trim() || null;
  }
  const same = (a: string[], b: string[]) => JSON.stringify([...a].sort()) === JSON.stringify([...b].sort());
  if (!same(draft.categories, original.categories)) out.categories = draft.categories;
  if (!same(draft.delivery_modes, original.delivery_modes)) out.delivery_modes = draft.delivery_modes;
  if (draft.fee_status !== original.fee_status) out.fee_status = draft.fee_status;
  const bring = list(draft.what_to_bring, /\n/);
  if (!same(bring, list(original.what_to_bring, /\n/))) out.what_to_bring = bring.length ? bring : null;
  const areas = list(draft.areas, /[,\s]+/);
  if (!same(areas, list(original.areas, /[,\s]+/))) out.areas = areas;
  const langs = list(draft.languages, /[,\s]+/).map((l) => l.toLowerCase());
  if (!same(langs, list(original.languages, /[,\s]+/))) out.languages = langs;
  return out as ServiceChanges;
}

function show(v: unknown): string {
  if (v === null || v === undefined || v === "") return "(not listed)";
  if (Array.isArray(v)) return v.length ? v.join(", ") : "(none)";
  return String(v);
}

export function EditorRecord({ id, locale }: { id: number; locale: Locale }) {
  const { call } = useStaff();
  const formId = useId();
  const [record, setRecord] = useState<AdminServiceDetail | null>(null);
  const [original, setOriginal] = useState<Draft | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<Notice>(null);
  const [conflict, setConflict] = useState(false);
  const [missing, setMissing] = useState(false);

  const load = useCallback(async () => {
    try {
      const d = await call((t) => admin.detail(t, id));
      setRecord(d);
      setOriginal(toDraft(d));
      setDraft(toDraft(d));
      setConflict(false);
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) setMissing(true);
      else setNotice({ tone: "error", text: "The record could not be loaded." });
    }
  }, [call, id]);

  useEffect(() => {
    void load();
  }, [load]);

  async function run(action: (token: string, version: number) => Promise<unknown>, done: string) {
    if (!record) return;
    setBusy(true);
    setNotice(null);
    try {
      await call((t) => action(t, record.version));
      setNote("");
      await load();
      setNotice({ tone: "ok", text: done });
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        setConflict(true);
      } else if (e instanceof ApiError && e.status === 422) {
        setNotice({
          tone: "error",
          text: "Some values are not valid. Check area and language codes, the web address (https://), and required fields.",
        });
      } else {
        setNotice({ tone: "error", text: "That did not work. Please try again." });
      }
    } finally {
      setBusy(false);
    }
  }

  if (missing)
    return (
      <div className="mx-auto max-w-4xl px-4 py-8">
        <p>This record does not exist.</p>
        <Link href={`/${locale}/editor`} className="underline">
          Back to records
        </Link>
      </div>
    );
  if (!record || !draft || !original)
    return (
      <div className="mx-auto max-w-4xl px-4 py-8">
        {notice ? (
          <p role="alert" className="rounded-md bg-danger-soft p-3 text-danger">
            {notice.text}
          </p>
        ) : (
          <p className="text-ink-muted">Loading…</p>
        )}
      </div>
    );

  const changes = changesFrom(original, draft);
  const changed = Object.keys(changes);
  const set = <K extends keyof Draft>(k: K, v: Draft[K]) => setDraft({ ...draft, [k]: v });
  const toggle = (k: "categories" | "delivery_modes", v: string) =>
    set(k, draft[k].includes(v) ? draft[k].filter((x) => x !== v) : [...draft[k], v]);
  const input = "min-h-11 rounded-md border border-[#8a969e] bg-surface px-3";
  const area = "rounded-md border border-[#8a969e] bg-surface px-3 py-2";

  const textField = (k: keyof Draft, label: string, hint?: string, rows = 0) => (
    <div className="grid gap-1">
      <label htmlFor={`${formId}-${k}`} className="font-medium">
        {label}
      </label>
      {rows ? (
        <textarea
          id={`${formId}-${k}`}
          rows={rows}
          value={draft[k] as string}
          onChange={(e) => set(k, e.target.value as never)}
          aria-describedby={hint ? `${formId}-${k}-hint` : undefined}
          className={area}
        />
      ) : (
        <input
          id={`${formId}-${k}`}
          value={draft[k] as string}
          onChange={(e) => set(k, e.target.value as never)}
          aria-describedby={hint ? `${formId}-${k}-hint` : undefined}
          className={input}
        />
      )}
      {hint && (
        <p id={`${formId}-${k}-hint`} className="text-sm text-ink-muted">
          {hint}
        </p>
      )}
    </div>
  );

  const publicationActions: [PublicationState, string][] = [
    ["published", "Publish"],
    ["draft", "Move to draft"],
    ["archived", "Withdraw"],
  ];

  return (
    <div className="mx-auto max-w-4xl px-4 py-8">
      <Link href={`/${locale}/editor`} className="text-sm underline">
        ← Records
      </Link>
      <h1 className="mt-2 text-2xl font-bold">{record.name}</h1>
      <p className="text-ink-muted">
        {record.organization} · {record.dataset} · version {record.version}
      </p>
      <div className="mt-2 flex flex-wrap gap-2 text-sm">
        <StateBadge value={record.review_state} />
        <StateBadge value={record.publication_state} />
        {record.open_corrections > 0 && (
          <Link
            href={`/${locale}/editor/corrections`}
            className="rounded-full bg-caution-soft px-2 py-0.5 font-medium text-caution underline"
          >
            {record.open_corrections} open correction {record.open_corrections === 1 ? "report" : "reports"}
          </Link>
        )}
        {record.publication_state === "published" && (
          <Link href={`/${locale}/resources/${record.slug}`} className="underline">
            View public page
          </Link>
        )}
      </div>

      {conflict && (
        <div role="alert" className="mt-4 rounded-md bg-caution-soft p-4 text-caution">
          <p className="font-semibold">Someone else changed this record while you were editing.</p>
          <p className="mt-1">Nothing was saved. Reload the latest version, then apply your edit again.</p>
          <button
            type="button"
            onClick={() => void load()}
            className="mt-3 min-h-11 rounded-md border border-line bg-surface px-4 font-medium text-ink"
          >
            Reload latest version
          </button>
        </div>
      )}
      {notice && (
        <p
          role={notice.tone === "error" ? "alert" : "status"}
          className={`mt-4 rounded-md p-3 ${notice.tone === "error" ? "bg-danger-soft text-danger" : "bg-primary-soft text-primary-strong"}`}
        >
          {notice.text}
        </p>
      )}

      <form
        className="mt-6 grid gap-5 rounded-[var(--radius-card)] border border-line bg-surface p-4 sm:p-6"
        onSubmit={(e) => {
          e.preventDefault();
          if (!changed.length) return;
          void run((t, v) => admin.edit(t, id, v, changes, note), "Saved. The record now needs a review.");
        }}
      >
        <h2 className="text-lg font-semibold">Listing</h2>
        {textField("name", "Service name")}
        {textField("description", "Description", undefined, 4)}
        {textField(
          "description_es",
          "Provider's Spanish description",
          "Only text the provider published in Spanish.",
          3,
        )}
        <fieldset className="grid gap-2">
          <legend className="font-medium">Categories</legend>
          <div className="flex flex-wrap gap-x-5 gap-y-2">
            {CATEGORIES.map(([v, label]) => (
              <label key={v} className="flex min-h-11 items-center gap-2">
                <input
                  type="checkbox"
                  checked={draft.categories.includes(v)}
                  onChange={() => toggle("categories", v)}
                  className="h-5 w-5"
                />
                {label}
              </label>
            ))}
          </div>
        </fieldset>
        <fieldset className="grid gap-2">
          <legend className="font-medium">How people get help</legend>
          <div className="flex flex-wrap gap-x-5 gap-y-2">
            {MODES.map(([v, label]) => (
              <label key={v} className="flex min-h-11 items-center gap-2">
                <input
                  type="checkbox"
                  checked={draft.delivery_modes.includes(v)}
                  onChange={() => toggle("delivery_modes", v)}
                  className="h-5 w-5"
                />
                {label}
              </label>
            ))}
          </div>
          <p className="text-sm text-ink-muted">Leave all unchecked if the source does not say.</p>
        </fieldset>
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="grid gap-1">
            <label htmlFor={`${formId}-fee`} className="font-medium">
              Cost
            </label>
            <select
              id={`${formId}-fee`}
              value={draft.fee_status}
              onChange={(e) => set("fee_status", e.target.value)}
              className={input}
            >
              {FEES.map(([v, label]) => (
                <option key={v} value={v}>
                  {label}
                </option>
              ))}
            </select>
          </div>
          {textField("fee_details", "Cost details")}
        </div>
        {textField("eligibility", "Who can use this service", "As the source states it. Never infer.", 3)}
        {textField("what_to_bring", "What to bring", "One item per line.", 3)}
        <div className="grid gap-4 sm:grid-cols-2">
          {textField("phone", "Phone")}
          {textField("email", "Email")}
        </div>
        {textField("url", "Web page", "Must start with https://")}
        {textField(
          "areas",
          "Service area codes",
          "Comma separated: IL-cook, IL-dupage, IL-kane, IL-will, IL (statewide) or US. Empty means not stated.",
        )}
        {textField("languages", "Languages the provider lists", "Comma separated language codes, such as en, es, ar.")}
        {textField("synonyms", "Search words", "Extra words people might search for, in any language.")}
        <div className="grid gap-1">
          <label htmlFor={`${formId}-note`} className="font-medium">
            Note for the history (optional)
          </label>
          <input
            id={`${formId}-note`}
            value={note}
            maxLength={1000}
            onChange={(e) => setNote(e.target.value)}
            className={input}
          />
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="submit"
            disabled={busy || !changed.length}
            className="min-h-11 rounded-md bg-primary px-6 font-semibold text-white hover:bg-primary-strong disabled:opacity-60"
          >
            Save changes
          </button>
          <span className="text-sm text-ink-muted" role="status">
            {changed.length ? `Changed: ${changed.join(", ")}` : "No unsaved changes"}
          </span>
        </div>
      </form>

      <section className="mt-6 grid gap-4 rounded-[var(--radius-card)] border border-line bg-surface p-4 sm:p-6">
        <h2 className="text-lg font-semibold">Review and publication</h2>
        <p className="text-sm text-ink-muted">
          Mark reviewed only after checking every field against the provider&apos;s source. Save or discard edits first.
        </p>
        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            disabled={busy || changed.length > 0 || record.review_state === "human_reviewed"}
            onClick={() => void run((t, v) => admin.review(t, id, v, note), "Marked as reviewed by a person.")}
            className="min-h-11 rounded-md border border-primary px-4 font-semibold text-primary-strong disabled:opacity-60"
          >
            Mark reviewed
          </button>
          {publicationActions
            .filter(([state]) => state !== record.publication_state)
            .map(([state, label]) => (
              <button
                key={state}
                type="button"
                disabled={busy || changed.length > 0}
                onClick={() =>
                  void run(
                    (t, v) => admin.publication(t, id, v, state, note),
                    `Now ${stateLabel(state).toLowerCase()}.`,
                  )
                }
                className="min-h-11 rounded-md border border-line px-4 font-medium disabled:opacity-60"
              >
                {label}
              </button>
            ))}
        </div>
      </section>

      <section className="mt-6">
        <h2 className="text-lg font-semibold">History</h2>
        <ol className="mt-3 grid gap-3">
          {record.revisions.map((rev, i) => {
            const previous = record.revisions[i + 1]?.snapshot as Record<string, unknown> | undefined;
            const diff = snapshotDiff(previous ?? null, rev.snapshot as Record<string, unknown>);
            return (
              <li key={String(rev.version)} className="rounded-md border border-line bg-surface p-3">
                <p className="text-sm">
                  <span className="font-semibold">Version {String(rev.version)}</span> ·{" "}
                  {rev.origin === "import" ? "import" : `editor ${String(rev.actor ?? "")}`} ·{" "}
                  {new Date(String(rev.created_at)).toLocaleString("en-US")}
                </p>
                {previous ? (
                  diff.length ? (
                    <table className="mt-2 w-full table-fixed text-sm">
                      <thead>
                        <tr className="text-start text-ink-muted">
                          <th className="w-1/5 text-start font-medium">Field</th>
                          <th className="text-start font-medium">Before</th>
                          <th className="text-start font-medium">After</th>
                        </tr>
                      </thead>
                      <tbody>
                        {diff.map((d) => (
                          <tr key={d.field} className="align-top">
                            <td className="py-1 pe-2 font-medium break-words">{d.field}</td>
                            <td className="py-1 pe-2 break-words text-danger">{show(d.before)}</td>
                            <td className="py-1 break-words text-primary-strong">{show(d.after)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  ) : (
                    <p className="mt-1 text-sm text-ink-muted">No field changes.</p>
                  )
                ) : (
                  <p className="mt-1 text-sm text-ink-muted">First recorded version.</p>
                )}
              </li>
            );
          })}
        </ol>
      </section>
    </div>
  );
}

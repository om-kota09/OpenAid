"use client";

import Link from "next/link";
import { useCallback, useEffect, useId, useState } from "react";

import { formatDate, getDictionary, type Locale } from "@/i18n";
import { memberApi, type MemberItem, type MemberPlan } from "@/lib/member";

import { IconButton, StepText } from "./PlanView";

type Call = <T>(fn: (token: string) => Promise<T>) => Promise<T>;

/** The signed-in member's plan, stored on the server (D-037). */
export function MemberPlanView({ locale, call }: { locale: Locale; call: Call }) {
  const t = getDictionary(locale);
  const p = t.plan;
  const [plan, setPlan] = useState<MemberPlan | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    call((tk) => memberApi.plan(tk))
      .then(setPlan)
      .catch(() => setFailed(true));
  }, [call]);

  /** Runs a change; the server's plan replaces ours. On failure the old plan stays shown. */
  const run = useCallback(
    async (fn: (token: string) => Promise<MemberPlan | void>) => {
      setFailed(false);
      try {
        const next = await call(fn);
        setPlan(next ?? (await call((tk) => memberApi.plan(tk))));
        return true;
      } catch {
        setFailed(true);
        return false;
      }
    },
    [call],
  );

  if (!plan) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-8">
        {failed ? (
          <p role="alert" className="rounded-md bg-danger-soft p-3 text-danger">
            {t.account.failed}
          </p>
        ) : (
          <p>{t.common.loading}</p>
        )}
      </div>
    );
  }

  const total = plan.items.reduce((n, i) => n + i.steps.length, 0);
  const done = plan.items.reduce((n, i) => n + i.steps.filter((s) => s.done).length, 0);

  return (
    <div className="mx-auto grid max-w-3xl gap-6 px-4 py-8">
      <header className="grid gap-2">
        <h1 className="text-2xl font-bold sm:text-3xl">{p.title}</h1>
        <p className="text-ink-muted">{p.intro}</p>
        <p className="no-print text-sm text-ink-muted">
          {p.savedToAccount} ·{" "}
          <Link href={`/${locale}/account`} className="underline">
            {t.common.nav.account}
          </Link>
        </p>
      </header>

      {failed && (
        <p role="alert" className="rounded-md bg-danger-soft p-3 text-danger">
          {p.syncFailed}
        </p>
      )}

      {plan.items.length === 0 ? (
        <div className="grid gap-3 rounded-[var(--radius-card)] border border-line bg-surface p-5">
          <p>{p.empty}</p>
          <Link
            href={`/${locale}/resources`}
            className="flex min-h-11 items-center justify-self-start rounded-md bg-primary px-5 font-semibold text-white"
          >
            {p.findHelp}
          </Link>
        </div>
      ) : (
        <>
          <div className="no-print flex flex-wrap items-center justify-between gap-3">
            <p className="font-medium" aria-live="polite">
              {p.progress(done, total)}
            </p>
            <button
              type="button"
              onClick={() => window.print()}
              className="min-h-11 rounded-md border border-line bg-surface px-4 font-medium"
            >
              {p.print}
            </button>
          </div>
          <ol className="grid gap-4">
            {plan.items.map((item, idx) => (
              <li key={item.id}>
                <MemberCard
                  item={item}
                  locale={locale}
                  first={idx === 0}
                  last={idx === plan.items.length - 1}
                  run={run}
                  index={idx}
                />
              </li>
            ))}
          </ol>
        </>
      )}
    </div>
  );
}

function MemberCard({
  item,
  locale,
  first,
  last,
  run,
  index,
}: {
  item: MemberItem;
  locale: Locale;
  first: boolean;
  last: boolean;
  run: (fn: (token: string) => Promise<MemberPlan | void>) => Promise<boolean>;
  index: number;
}) {
  const t = getDictionary(locale);
  const p = t.plan;
  const id = useId();
  const [note, setNote] = useState(item.note ?? "");
  const [noteSaved, setNoteSaved] = useState(false);
  const [newStep, setNewStep] = useState("");
  const headingId = `${id}-h`;

  useEffect(() => setNote(item.note ?? ""), [item.note]);

  return (
    <article
      aria-labelledby={headingId}
      className="grid gap-3 rounded-[var(--radius-card)] border border-line bg-surface p-4 sm:p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="grid gap-0.5">
          <h2 id={headingId} lang="en" dir="auto" className="text-lg font-semibold">
            {item.status === "removed" || item.status === "withdrawn" ? (
              item.name
            ) : (
              <Link
                href={`/${locale}/resources/${item.slug}`}
                className="text-primary-strong underline-offset-4 hover:underline"
              >
                {item.name}
              </Link>
            )}
          </h2>
          <p lang="en" dir="auto" className="text-ink-muted">
            {item.organization}
          </p>
          {item.checked_at && (
            <p className="text-sm text-ink-muted">{t.results.checked(formatDate(item.checked_at, locale))}</p>
          )}
        </div>
        <div className="no-print flex gap-1">
          <IconButton
            label={p.moveUp(item.name)}
            disabled={first}
            onClick={() => void run((tk) => memberApi.update(tk, item.slug, { position: index - 1 }))}
          >
            ↑
          </IconButton>
          <IconButton
            label={p.moveDown(item.name)}
            disabled={last}
            onClick={() => void run((tk) => memberApi.update(tk, item.slug, { position: index + 1 }))}
          >
            ↓
          </IconButton>
          <IconButton label={p.remove(item.name)} onClick={() => void run((tk) => memberApi.unsave(tk, item.slug))}>
            ✕
          </IconButton>
        </div>
      </div>

      {item.status === "changed" && (
        <p role="status" className="rounded-md bg-caution-soft p-3 text-caution">
          {p.changed}
        </p>
      )}
      {(item.status === "withdrawn" || item.status === "removed") && (
        <p role="status" className="rounded-md bg-danger-soft p-3 text-danger">
          {p.gone}
        </p>
      )}

      <fieldset>
        <legend className="sr-only">{p.steps(item.name)}</legend>
        <ul className="grid gap-2">
          {item.steps.map((s) => (
            <li key={s.id} className="flex items-start gap-2">
              <label className="flex min-h-11 flex-1 items-start gap-3">
                <input
                  type="checkbox"
                  checked={s.done}
                  onChange={() => void run((tk) => memberApi.updateStep(tk, s.id, { done: !s.done }))}
                  className="mt-1 size-5 shrink-0 accent-primary"
                />
                <StepText step={s} organization={item.organization} locale={locale} />
              </label>
              {s.kind === "custom" && (
                <span className="no-print">
                  <IconButton label={p.removeStep} onClick={() => void run((tk) => memberApi.deleteStep(tk, s.id))}>
                    ✕
                  </IconButton>
                </span>
              )}
            </li>
          ))}
        </ul>
      </fieldset>

      <form
        className="no-print flex flex-wrap items-end gap-2"
        onSubmit={async (e) => {
          e.preventDefault();
          const text = newStep.trim();
          if (!text) return;
          if (await run((tk) => memberApi.addStep(tk, item.slug, text))) setNewStep("");
        }}
      >
        <div className="grid flex-1 gap-1">
          <label htmlFor={`${id}-step`} className="text-sm font-medium">
            {p.addStep}
          </label>
          <input
            id={`${id}-step`}
            value={newStep}
            maxLength={500}
            onChange={(e) => setNewStep(e.target.value)}
            className="min-h-11 rounded-md border border-[#8a969e] bg-surface px-3"
          />
        </div>
        <button
          type="submit"
          className="min-h-11 rounded-md border border-primary px-4 font-medium text-primary-strong"
        >
          {p.addStepButton}
        </button>
      </form>

      <form
        className="grid gap-1"
        onSubmit={async (e) => {
          e.preventDefault();
          setNoteSaved(await run((tk) => memberApi.update(tk, item.slug, { note })));
        }}
      >
        <label htmlFor={`${id}-note`} className="text-sm font-medium">
          {p.note}
        </label>
        <textarea
          id={`${id}-note`}
          value={note}
          rows={2}
          maxLength={4000}
          onChange={(e) => {
            setNote(e.target.value);
            setNoteSaved(false);
          }}
          aria-describedby={`${id}-note-hint`}
          className="rounded-md border border-[#8a969e] bg-surface px-3 py-2"
        />
        <p id={`${id}-note-hint`} className="text-sm text-ink-muted">
          {p.noteHint}
        </p>
        <div className="no-print flex items-center gap-3">
          <button type="submit" className="min-h-11 rounded-md border border-line px-4 font-medium">
            {p.saveNote}
          </button>
          {noteSaved && (
            <span role="status" className="text-sm text-primary-strong">
              {p.noteSaved}
            </span>
          )}
        </div>
      </form>
    </article>
  );
}

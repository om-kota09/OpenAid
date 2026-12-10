"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { formatDate, getDictionary, type Locale } from "@/i18n";
import { ApiError, api } from "@/lib/api";
import { useMember } from "@/lib/member";
import { telHref } from "@/lib/phone";
import {
  PLAN_EVENT,
  clearPlan,
  loadPlan,
  moveItem,
  removeItem,
  savePlan,
  toggleStep,
  type GuestPlan,
  type PlanItem,
  type PlanStep,
} from "@/lib/plan";

import { MemberPlanView } from "./MemberPlanView";

type Freshness = "current" | "changed" | "gone";

export function PlanView({ locale }: { locale: Locale }) {
  const t = getDictionary(locale);
  const { state, call } = useMember();
  if (state.kind === "loading") return <p className="mx-auto max-w-3xl px-4 py-8">{t.common.loading}</p>;
  if (state.kind === "member") return <MemberPlanView locale={locale} call={call} />;
  return <GuestPlanView locale={locale} canSignIn={state.kind === "guest"} />;
}

function GuestPlanView({ locale, canSignIn }: { locale: Locale; canSignIn: boolean }) {
  const t = getDictionary(locale);
  const p = t.plan;
  const [plan, setPlan] = useState<GuestPlan | null>(null);
  const [freshness, setFreshness] = useState<Record<string, Freshness>>({});
  const [confirming, setConfirming] = useState(false);
  const [cleared, setCleared] = useState(false);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const clearButtonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const sync = () => setPlan(loadPlan());
    sync();
    window.addEventListener(PLAN_EVENT, sync);
    return () => window.removeEventListener(PLAN_EVENT, sync);
  }, []);

  // Compare saved versions with the live listing so changes and withdrawals are visible.
  const slugs = plan?.items.map((i) => `${i.slug}@${i.version}`).join(",") ?? "";
  useEffect(() => {
    if (!plan) return;
    let cancelled = false;
    for (const item of plan.items) {
      api.resource(item.slug).then(
        (r) =>
          !cancelled &&
          setFreshness((f) => ({ ...f, [item.slug]: r.version === item.version ? "current" : "changed" })),
        (e) => {
          if (!cancelled && e instanceof ApiError && e.status === 404)
            setFreshness((f) => ({ ...f, [item.slug]: "gone" }));
        },
      );
    }
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slugs]);

  useEffect(() => {
    const d = dialogRef.current;
    if (!d) return;
    if (confirming && !d.open) d.showModal();
    if (!confirming && d.open) d.close();
  }, [confirming]);

  const update = (next: GuestPlan) => {
    savePlan(next);
    setPlan(next);
  };

  if (!plan) return <p className="mx-auto max-w-3xl px-4 py-8">{t.common.loading}</p>;

  const total = plan.items.reduce((n, i) => n + i.steps.length, 0);
  const done = plan.items.reduce((n, i) => n + i.steps.filter((s) => s.done).length, 0);

  return (
    <div className="mx-auto grid max-w-3xl gap-6 px-4 py-8">
      <header className="grid gap-2">
        <h1 className="page-title">{p.title}</h1>
        <p className="text-ink-muted">{p.intro}</p>
      </header>

      <div
        role="note"
        className="no-print rounded-[var(--radius-card)] border border-[#e8d3a3] bg-caution-soft p-4 text-caution"
      >
        {p.sharedWarning}
        {canSignIn && (
          <>
            {" "}
            <Link href={`/${locale}/account`} className="font-semibold underline">
              {p.signInToSave}
            </Link>
          </>
        )}
      </div>

      {cleared && (
        <p role="status" className="rounded-md bg-primary-soft p-3 text-primary-strong">
          {p.cleared}
        </p>
      )}

      {plan.items.length === 0 ? (
        <div className="grid gap-3 card p-5">
          <p>{p.empty}</p>
          <Link
            href={`/${locale}/resources`}
            className="flex min-h-11 items-center justify-self-start press rounded-md bg-primary px-5 font-semibold text-white shadow-sm hover:bg-primary-strong"
          >
            {p.findHelp}
          </Link>
        </div>
      ) : (
        <>
          <div className="no-print flex flex-wrap items-center justify-between gap-3">
            <div className="grid min-w-48 flex-1 gap-2">
              <p className="font-medium" aria-live="polite">
                {p.progress(done, total)}
              </p>
              <div aria-hidden="true" className="h-2 max-w-xs overflow-hidden rounded-full bg-line">
                <div
                  className="h-full origin-left rounded-full bg-primary transition-transform duration-300 ease-[var(--ease-out)] rtl:origin-right"
                  style={{ transform: `scaleX(${total ? done / total : 0})` }}
                />
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => window.print()}
                className="min-h-11 rounded-md border border-line-strong bg-surface px-4 font-medium hover:bg-canvas"
              >
                {p.print}
              </button>
              <button
                ref={clearButtonRef}
                type="button"
                onClick={() => setConfirming(true)}
                className="min-h-11 rounded-md border border-danger bg-surface px-4 font-medium text-danger"
              >
                {p.clear}
              </button>
            </div>
          </div>
          <ol className="grid gap-4">
            {plan.items.map((item, idx) => (
              <li key={item.slug}>
                <PlanCard
                  item={item}
                  locale={locale}
                  freshness={freshness[item.slug]}
                  first={idx === 0}
                  last={idx === plan.items.length - 1}
                  onToggle={(stepId) => update(toggleStep(plan, item.slug, stepId))}
                  onMove={(d) => update(moveItem(plan, item.slug, d))}
                  onRemove={() => update(removeItem(plan, item.slug))}
                />
              </li>
            ))}
          </ol>
        </>
      )}

      <dialog
        ref={dialogRef}
        aria-labelledby="clear-title"
        aria-describedby="clear-body"
        onClose={() => setConfirming(false)}
        className="m-auto max-w-md rounded-[var(--radius-card)] border border-line p-6 backdrop:bg-black/40"
      >
        <h2 id="clear-title" className="text-xl font-semibold">
          {p.clearTitle}
        </h2>
        <p id="clear-body" className="mt-2">
          {p.clearBody}
        </p>
        <div className="mt-5 flex flex-wrap justify-end gap-2">
          <button
            type="button"
            autoFocus
            onClick={() => {
              setConfirming(false);
              clearButtonRef.current?.focus();
            }}
            className="min-h-11 rounded-md border border-line-strong bg-surface px-4 font-medium hover:bg-canvas"
          >
            {p.cancel}
          </button>
          <button
            type="button"
            onClick={() => {
              clearPlan();
              setConfirming(false);
              setCleared(true);
            }}
            className="min-h-11 rounded-md bg-danger px-4 font-semibold text-white"
          >
            {p.clearConfirm}
          </button>
        </div>
      </dialog>
    </div>
  );
}

function PlanCard({
  item,
  locale,
  freshness,
  first,
  last,
  onToggle,
  onMove,
  onRemove,
}: {
  item: PlanItem;
  locale: Locale;
  freshness: Freshness | undefined;
  first: boolean;
  last: boolean;
  onToggle: (stepId: string) => void;
  onMove: (delta: -1 | 1) => void;
  onRemove: () => void;
}) {
  const t = getDictionary(locale);
  const p = t.plan;
  const headingId = `plan-${item.slug}`;
  return (
    <article aria-labelledby={headingId} className="grid gap-3 card p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="grid gap-0.5">
          <h2 id={headingId} lang="en" dir="auto" className="text-lg font-semibold">
            <Link
              href={`/${locale}/resources/${item.slug}`}
              className="text-primary-strong underline-offset-4 hover:underline"
            >
              {item.name}
            </Link>
          </h2>
          <p lang="en" dir="auto" className="text-ink-muted">
            {item.organization}
          </p>
          {item.checkedAt && (
            <p className="text-sm text-ink-muted">{t.results.checked(formatDate(item.checkedAt, locale))}</p>
          )}
        </div>
        <div className="no-print flex gap-1">
          <IconButton label={p.moveUp(item.name)} disabled={first} onClick={() => onMove(-1)}>
            ↑
          </IconButton>
          <IconButton label={p.moveDown(item.name)} disabled={last} onClick={() => onMove(1)}>
            ↓
          </IconButton>
          <IconButton label={p.remove(item.name)} onClick={onRemove}>
            ✕
          </IconButton>
        </div>
      </div>
      {freshness === "changed" && (
        <p role="status" className="rounded-md bg-caution-soft p-3 text-caution">
          {p.changed}
        </p>
      )}
      {freshness === "gone" && (
        <p role="status" className="rounded-md bg-danger-soft p-3 text-danger">
          {p.gone}
        </p>
      )}
      <fieldset>
        <legend className="sr-only">{p.steps(item.name)}</legend>
        <ul className="grid gap-2">
          {item.steps.map((s) => (
            <li key={s.id}>
              <label className="-mx-2 flex min-h-11 cursor-pointer items-start gap-3 rounded-md px-2 py-1.5 hover:bg-canvas">
                <input
                  type="checkbox"
                  checked={s.done}
                  onChange={() => onToggle(s.id)}
                  className="mt-1 size-5 shrink-0 accent-primary"
                />
                <StepText step={s} organization={item.organization} locale={locale} />
              </label>
            </li>
          ))}
        </ul>
      </fieldset>
    </article>
  );
}

export function StepText({
  step,
  organization,
  locale,
}: {
  step: Pick<PlanStep, "text" | "done"> & { kind: string };
  organization: string;
  locale: Locale;
}) {
  const p = getDictionary(locale).plan;
  const cls = step.done ? "text-ink-muted" : "";
  switch (step.kind) {
    case "requirement":
      return (
        <span className={cls}>
          {p.requirement}{" "}
          <q lang="en" dir="auto">
            {step.text}
          </q>
        </span>
      );
    case "bring":
      return (
        <span className={cls}>
          {p.bring}{" "}
          <span lang="en" dir="auto">
            {step.text}
          </span>
        </span>
      );
    case "contact":
      return (
        <span className={cls}>
          {step.text ? p.contact(organization) : p.contactNoPhone(organization)}
          {step.text && (
            <>
              {": "}
              <a href={telHref(step.text)} className="whitespace-nowrap text-primary-strong underline">
                <bdi dir="ltr">{step.text}</bdi>
              </a>
            </>
          )}
        </span>
      );
    case "suggestion":
      return <span className={`italic ${cls}`}>{p.suggestion}</span>;
    default:
      // The member's own step, in their own words.
      return (
        <span className={cls} dir="auto">
          {step.text}
        </span>
      );
  }
}

export function IconButton({
  label,
  onClick,
  disabled,
  children,
}: {
  label: string;
  onClick: () => void;
  disabled?: boolean;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      disabled={disabled}
      onClick={onClick}
      className="flex size-11 items-center justify-center rounded-md border border-line bg-surface text-lg disabled:opacity-40"
    >
      <span aria-hidden="true">{children}</span>
    </button>
  );
}

"use client";

import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";

import { countyLabel, getDictionary, languageName, type Locale } from "@/i18n";
import type { Category, DeliveryMode } from "@/lib/api";
import { CATEGORIES, LAUNCH_COUNTIES, MODES, PROVIDER_LANGUAGES, filtersToParams } from "@/lib/filters";

type Answers = {
  need: Category | null;
  area: string;
  language: string | null;
  mode: DeliveryMode | null;
  lowCost: boolean | null;
};

const STEPS = ["need", "area", "language", "mode", "cost"] as const;
type Step = (typeof STEPS)[number] | "review";

/**
 * Answers live in component state only: nothing is written to storage, and only the
 * resulting directory filters (never free text beyond the area) reach the URL.
 */
export function Navigator({ locale }: { locale: Locale }) {
  const t = getDictionary(locale);
  const n = t.navigator;
  const router = useRouter();
  const [step, setStep] = useState<Step>("need");
  const [answers, setAnswers] = useState<Answers>({
    need: null,
    area: "",
    language: null,
    mode: null,
    lowCost: null,
  });
  const headingRef = useRef<HTMLHeadingElement>(null);
  const firstRender = useRef(true);
  const id = useId();

  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    headingRef.current?.focus();
  }, [step]);

  const index = step === "review" ? STEPS.length : STEPS.indexOf(step);
  const go = (delta: number) => setStep(index + delta >= STEPS.length ? "review" : STEPS[Math.max(0, index + delta)]);
  const set = <K extends keyof Answers>(key: K, value: Answers[K]) => setAnswers((a) => ({ ...a, [key]: value }));

  function showResults() {
    const params = filtersToParams({
      categories: answers.need ? [answers.need] : [],
      area: answers.area.trim() || null,
      languages: answers.language ? [answers.language] : [],
      modes: answers.mode ? [answers.mode] : [],
      fees: answers.lowCost ? ["free", "sliding_scale"] : [],
    });
    router.push(`/${locale}/resources${params.size ? `?${params}` : ""}`);
  }

  const question: Record<(typeof STEPS)[number], string> = {
    need: n.need,
    area: n.area,
    language: n.language,
    mode: n.mode,
    cost: n.cost,
  };

  const summary: [Step, string, string | null][] = [
    ["need", n.need, answers.need ? t.categories[answers.need] : null],
    ["area", n.area, answers.area.trim() || null],
    ["language", n.language, answers.language ? languageName(answers.language, locale) : null],
    ["mode", n.mode, answers.mode ? t.modes[answers.mode] : null],
    ["cost", n.cost, answers.lowCost === null ? null : answers.lowCost ? n.costYes : n.any],
  ];

  return (
    <div className="mx-auto grid max-w-2xl gap-6 px-4 py-8">
      <div className="grid gap-2">
        <p className="text-sm font-semibold uppercase tracking-wide text-primary-strong">{n.title}</p>
        {step === "need" && <p className="text-ink-muted">{n.intro}</p>}
      </div>

      {step !== "review" ? (
        <form
          className="grid gap-5 rounded-[var(--radius-card)] border border-line bg-surface p-4 sm:p-6"
          onSubmit={(e) => {
            e.preventDefault();
            go(1);
          }}
        >
          <p className="text-sm text-ink-muted" aria-live="polite">
            {n.progress(index + 1, STEPS.length)}
          </p>
          <div
            className="h-2 overflow-hidden rounded-full bg-canvas"
            role="progressbar"
            aria-label={n.progress(index + 1, STEPS.length)}
            aria-valuemin={1}
            aria-valuemax={STEPS.length}
            aria-valuenow={index + 1}
          >
            <div className="h-full bg-primary" style={{ width: `${((index + 1) / STEPS.length) * 100}%` }} />
          </div>

          {step === "area" ? (
            <div className="grid gap-2">
              <h1 ref={headingRef} tabIndex={-1} className="text-2xl font-bold focus:outline-none">
                <label htmlFor={`${id}-area`}>{question.area}</label>
              </h1>
              <p id={`${id}-area-hint`} className="text-ink-muted">
                {n.areaHint}
              </p>
              <input
                id={`${id}-area`}
                value={answers.area}
                maxLength={80}
                autoComplete="address-level2"
                aria-describedby={`${id}-area-hint`}
                onChange={(e) => set("area", e.target.value)}
                className="min-h-11 rounded-md border border-[#8a969e] bg-surface px-3"
              />
              <div className="flex flex-wrap gap-2">
                {LAUNCH_COUNTIES.map((c) => (
                  <button
                    key={c}
                    type="button"
                    onClick={() => set("area", c)}
                    aria-pressed={answers.area === c}
                    className={`min-h-11 rounded-md border px-3 text-sm font-medium ${
                      answers.area === c
                        ? "border-primary bg-primary-soft text-primary-strong"
                        : "border-line bg-surface"
                    }`}
                  >
                    {countyLabel(c, locale)}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <fieldset className="grid gap-2">
              <legend className="mb-2">
                <h1 ref={headingRef} tabIndex={-1} className="text-2xl font-bold focus:outline-none">
                  {question[step]}
                </h1>
              </legend>
              {step === "need" &&
                CATEGORIES.map((c) => (
                  <Choice
                    key={c}
                    name="need"
                    label={t.categories[c]}
                    hint={t.categoryHints[c]}
                    checked={answers.need === c}
                    onChange={() => set("need", c)}
                  />
                ))}
              {step === "language" && (
                <>
                  <Choice
                    name="language"
                    label={n.any}
                    checked={answers.language === null}
                    onChange={() => set("language", null)}
                  />
                  {PROVIDER_LANGUAGES.map((l) => (
                    <Choice
                      key={l}
                      name="language"
                      label={languageName(l, locale)}
                      checked={answers.language === l}
                      onChange={() => set("language", l)}
                    />
                  ))}
                </>
              )}
              {step === "mode" && (
                <>
                  <Choice
                    name="mode"
                    label={n.any}
                    checked={answers.mode === null}
                    onChange={() => set("mode", null)}
                  />
                  {MODES.map((m) => (
                    <Choice
                      key={m}
                      name="mode"
                      label={t.modes[m]}
                      checked={answers.mode === m}
                      onChange={() => set("mode", m)}
                    />
                  ))}
                </>
              )}
              {step === "cost" && (
                <>
                  <Choice
                    name="cost"
                    label={n.costYes}
                    checked={answers.lowCost === true}
                    onChange={() => set("lowCost", true)}
                  />
                  <Choice
                    name="cost"
                    label={n.any}
                    checked={answers.lowCost === false}
                    onChange={() => set("lowCost", false)}
                  />
                </>
              )}
            </fieldset>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3">
            <button
              type="button"
              onClick={() => go(-1)}
              disabled={index === 0}
              className="min-h-11 rounded-md border border-line bg-surface px-4 font-medium disabled:invisible"
            >
              {n.back}
            </button>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => go(1)}
                className="min-h-11 rounded-md px-4 font-medium text-primary-strong underline underline-offset-4"
              >
                {n.skip}
              </button>
              <button
                type="submit"
                className="min-h-11 rounded-md bg-primary px-6 font-semibold text-white hover:bg-primary-strong"
              >
                {n.next}
              </button>
            </div>
          </div>
          <p className="text-sm text-ink-muted">{n.answersPrivate}</p>
        </form>
      ) : (
        <section className="grid gap-5 rounded-[var(--radius-card)] border border-line bg-surface p-4 sm:p-6">
          <h1 ref={headingRef} tabIndex={-1} className="text-2xl font-bold focus:outline-none">
            {n.reviewTitle}
          </h1>
          <dl className="grid gap-4">
            {summary.map(([key, label, value]) => (
              <div key={key} className="grid gap-0.5 border-b border-line pb-3">
                <dt className="font-medium">{label}</dt>
                <dd className="flex flex-wrap items-center justify-between gap-2">
                  <span className={value ? "" : "italic text-ink-muted"}>{value ?? n.skipped}</span>
                  <button
                    type="button"
                    onClick={() => setStep(key)}
                    aria-label={`${n.change}: ${label}`}
                    className="min-h-11 rounded-md px-3 font-medium text-primary-strong underline underline-offset-4"
                  >
                    {n.change}
                  </button>
                </dd>
              </div>
            ))}
          </dl>
          <div className="flex flex-wrap justify-between gap-3">
            <button
              type="button"
              onClick={() => setStep("cost")}
              className="min-h-11 rounded-md border border-line bg-surface px-4 font-medium"
            >
              {n.back}
            </button>
            <button
              type="button"
              onClick={showResults}
              className="min-h-11 rounded-md bg-primary px-6 font-semibold text-white hover:bg-primary-strong"
            >
              {n.showResults}
            </button>
          </div>
        </section>
      )}
    </div>
  );
}

function Choice({
  name,
  label,
  hint,
  checked,
  onChange,
}: {
  name: string;
  label: string;
  hint?: string;
  checked: boolean;
  onChange: () => void;
}) {
  return (
    <label
      className={`flex min-h-11 cursor-pointer items-start gap-3 rounded-md border p-3 ${
        checked ? "border-primary bg-primary-soft" : "border-line"
      }`}
    >
      <input
        type="radio"
        name={name}
        checked={checked}
        onChange={onChange}
        className="mt-1 size-5 shrink-0 accent-primary"
      />
      <span className="grid">
        <span className="font-medium">{label}</span>
        {hint && <span className="text-sm text-ink-muted">{hint}</span>}
      </span>
    </label>
  );
}

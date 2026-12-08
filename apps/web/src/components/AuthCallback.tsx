"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { getDictionary, type Locale } from "@/i18n";
import { accessToken, completeSignInFromUrl, loadAuthConfig } from "@/lib/auth";
import { memberApi } from "@/lib/member";
import { loadPlan, savePlan, type GuestPlan } from "@/lib/plan";

type State =
  | { kind: "working" }
  | { kind: "failed" }
  | { kind: "ask"; guest: GuestPlan }
  | { kind: "merging"; guest: GuestPlan }
  | { kind: "mergeFailed"; guest: GuestPlan }
  | { kind: "merged"; added: number; skipped: number };

/**
 * Completes an emailed sign-in link, then offers a one-time, explicit merge of this tab's
 * guest plan. The guest plan is cleared only after the server confirms the
 * merge; on failure it stays in the tab and the member can retry.
 */
export function AuthCallback({ locale }: { locale: Locale }) {
  const t = getDictionary(locale);
  const a = t.account;
  const router = useRouter();
  const [state, setState] = useState<State>({ kind: "working" });

  useEffect(() => {
    const session = completeSignInFromUrl();
    if (!session) return setState({ kind: "failed" });
    const guest = loadPlan();
    if (guest.items.length) setState({ kind: "ask", guest });
    else router.replace(`/${locale}/plan`);
  }, [locale, router]);

  async function merge(guest: GuestPlan) {
    setState({ kind: "merging", guest });
    try {
      const cfg = await loadAuthConfig();
      const token = cfg ? await accessToken(cfg) : null;
      if (!token) throw new Error("no session");
      const result = await memberApi.merge(token, guest);
      savePlan({ v: 1, items: [] }); // only after the server confirmed
      setState({ kind: "merged", added: result.added, skipped: result.skipped.length });
    } catch {
      setState({ kind: "mergeFailed", guest });
    }
  }

  const box = "mx-auto grid max-w-xl gap-4 px-4 py-10";
  const primary =
    "min-h-11 rounded-md bg-primary px-5 font-semibold text-white shadow-sm hover:bg-primary-strong disabled:opacity-60";
  const secondary = "min-h-11 rounded-md border border-line-strong bg-surface px-4 font-medium hover:bg-canvas";

  if (state.kind === "working") return <p className={box}>{a.signingIn}</p>;
  if (state.kind === "failed")
    return (
      <div className={box}>
        <p role="alert">{a.linkFailed}</p>
        <Link href={`/${locale}/account`} className="underline">
          {a.title}
        </Link>
      </div>
    );
  if (state.kind === "merged")
    return (
      <div className={box}>
        <p role="status" className="rounded-md bg-primary-soft p-3 text-primary-strong">
          {a.merged(state.added)} {state.skipped > 0 && a.mergeSkipped}
        </p>
        <Link href={`/${locale}/plan`} className={`${primary} flex items-center justify-self-start`}>
          {a.continue}
        </Link>
      </div>
    );

  return (
    <div className={box}>
      <h1 className="page-title">{a.mergeTitle(state.guest.items.length)}</h1>
      <p>{a.mergeBody}</p>
      {state.kind === "mergeFailed" && (
        <p role="alert" className="rounded-md bg-danger-soft p-3 text-danger">
          {a.mergeFailed}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          disabled={state.kind === "merging"}
          onClick={() => void merge(state.guest)}
          className={primary}
        >
          {a.mergeYes}
        </button>
        <button type="button" onClick={() => router.replace(`/${locale}/plan`)} className={secondary}>
          {a.mergeNo}
        </button>
      </div>
    </div>
  );
}

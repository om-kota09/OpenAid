"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { getDictionary, type Locale } from "@/i18n";
import type { ResourceDetail } from "@/lib/api";
import { memberApi, useMember } from "@/lib/member";
import { PLAN_EVENT, addItem, itemFromResource, loadPlan, savePlan } from "@/lib/plan";

export function AddToPlan({ resource, locale }: { resource: ResourceDetail; locale: Locale }) {
  const t = getDictionary(locale).plan;
  const [inPlan, setInPlan] = useState(false);
  const [failed, setFailed] = useState(false);

  const { state, call } = useMember();
  const member = state.kind === "member";

  useEffect(() => {
    if (member) {
      call((tk) => memberApi.plan(tk))
        .then((pl) => setInPlan(pl.items.some((i) => i.slug === resource.slug)))
        .catch(() => setInPlan(false));
      return;
    }
    const sync = () => setInPlan(loadPlan().items.some((i) => i.slug === resource.slug));
    sync();
    window.addEventListener(PLAN_EVENT, sync);
    return () => window.removeEventListener(PLAN_EVENT, sync);
  }, [resource.slug, member, call]);

  if (inPlan) {
    return (
      <p role="status" className="grid gap-1">
        <span className="font-medium text-primary-strong">✓ {t.added}</span>
        <Link
          href={`/${locale}/plan`}
          className="flex min-h-11 items-center text-primary-strong underline underline-offset-4"
        >
          {t.viewPlan}
        </Link>
      </p>
    );
  }
  return (
    <div className="grid gap-1">
      <button
        type="button"
        onClick={async () => {
          if (member) {
            try {
              await call((tk) => memberApi.save(tk, resource.slug));
              setInPlan(true);
              setFailed(false);
            } catch {
              setFailed(true);
            }
            return;
          }
          const ok = savePlan(addItem(loadPlan(), itemFromResource(resource)));
          setFailed(!ok);
        }}
        className="min-h-11 rounded-md border border-primary px-4 font-medium text-primary-strong hover:bg-primary-soft"
      >
        {t.add}
      </button>
      {failed && (
        <p role="alert" className="text-sm text-danger">
          {member ? t.syncFailed : t.storageFailed}
        </p>
      )}
    </div>
  );
}

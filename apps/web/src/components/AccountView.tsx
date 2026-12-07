"use client";

import { useId, useState } from "react";

import { getDictionary, type Locale } from "@/i18n";
import { requestEmailLink, signOut } from "@/lib/auth";
import { memberApi, useMember } from "@/lib/member";

export function AccountView({ locale }: { locale: Locale }) {
  const t = getDictionary(locale);
  const a = t.account;
  const id = useId();
  const { state, call, refresh } = useMember();
  const [email, setEmail] = useState("");
  const [status, setStatus] = useState<"idle" | "sending" | "sent" | "sendFailed">("idle");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [notice, setNotice] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  if (state.kind === "loading") return <p className="mx-auto max-w-xl px-4 py-10">{t.common.loading}</p>;

  const box = "mx-auto grid max-w-xl gap-6 px-4 py-10";
  const panel = "grid gap-3 rounded-[var(--radius-card)] border border-line bg-surface p-4 sm:p-6";

  if (state.kind === "unavailable") {
    return (
      <div className={box}>
        <h1 className="text-2xl font-bold sm:text-3xl">{a.title}</h1>
        <p>{a.unavailable}</p>
      </div>
    );
  }

  if (state.kind === "guest") {
    return (
      <div className={box}>
        <header className="grid gap-2">
          <h1 className="text-2xl font-bold sm:text-3xl">{a.title}</h1>
          <p className="text-ink-muted">{a.intro}</p>
        </header>
        <form
          className={panel}
          noValidate
          onSubmit={async (e) => {
            e.preventDefault();
            if (!email.includes("@")) return setStatus("sendFailed");
            setStatus("sending");
            try {
              await requestEmailLink(state.cfg, email.trim(), `${window.location.origin}/${locale}/auth/callback`);
              setStatus("sent");
            } catch {
              setStatus("sendFailed");
            }
          }}
        >
          {status === "sent" ? (
            <p role="status" className="rounded-md bg-primary-soft p-3 text-primary-strong">
              {a.sent(email.trim())}
            </p>
          ) : (
            <>
              <label htmlFor={`${id}-email`} className="font-medium">
                {a.emailLabel}
              </label>
              <input
                id={`${id}-email`}
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                aria-invalid={status === "sendFailed"}
                className="min-h-11 rounded-md border border-[#8a969e] bg-surface px-3"
              />
              {status === "sendFailed" && (
                <p role="alert" className="text-danger">
                  {a.sendFailed}
                </p>
              )}
              <button
                type="submit"
                disabled={status === "sending"}
                className="min-h-11 justify-self-start rounded-md bg-primary px-5 font-semibold text-white disabled:opacity-60"
              >
                {status === "sending" ? a.sending : a.send}
              </button>
            </>
          )}
          <p className="text-sm text-ink-muted">{a.privacy}</p>
        </form>
      </div>
    );
  }

  return (
    <div className={box}>
      <header className="grid gap-2">
        <h1 className="text-2xl font-bold sm:text-3xl">{a.title}</h1>
        <p>{a.signedInAs(state.email)}</p>
      </header>

      {notice && (
        <p
          role={notice.tone === "error" ? "alert" : "status"}
          className={`rounded-md p-3 ${notice.tone === "error" ? "bg-danger-soft text-danger" : "bg-primary-soft text-primary-strong"}`}
        >
          {notice.text}
        </p>
      )}

      <section className={panel}>
        <h2 className="text-lg font-semibold">{a.export}</h2>
        <p className="text-sm text-ink-muted">{a.exportHint}</p>
        <button
          type="button"
          onClick={async () => {
            try {
              const blob = await call((tk) => memberApi.exportData(tk));
              const url = URL.createObjectURL(blob);
              const link = document.createElement("a");
              link.href = url;
              link.download = "openaid-my-data.json";
              link.click();
              URL.revokeObjectURL(url);
            } catch {
              setNotice({ tone: "error", text: a.failed });
            }
          }}
          className="min-h-11 justify-self-start rounded-md border border-primary px-4 font-semibold text-primary-strong"
        >
          {a.export}
        </button>
      </section>

      <section className={panel}>
        <h2 className="text-lg font-semibold">{a.deleteTitle}</h2>
        <p className="text-sm">{a.deleteBody}</p>
        <label className="flex min-h-11 items-center gap-3">
          <input
            type="checkbox"
            checked={confirmDelete}
            onChange={(e) => setConfirmDelete(e.target.checked)}
            className="size-5 accent-danger"
          />
          {a.deleteConfirm}
        </label>
        <button
          type="button"
          disabled={!confirmDelete}
          onClick={async () => {
            try {
              await call((tk) => memberApi.deleteData(tk));
              setConfirmDelete(false);
              setNotice({ tone: "ok", text: a.deleted });
            } catch {
              setNotice({ tone: "error", text: a.failed });
            }
          }}
          className="min-h-11 justify-self-start rounded-md bg-danger px-4 font-semibold text-white disabled:opacity-50"
        >
          {a.deleteButton}
        </button>
      </section>

      <button
        type="button"
        onClick={async () => {
          await signOut(state.cfg);
          await refresh();
        }}
        className="min-h-11 justify-self-start rounded-md border border-line px-4 font-medium"
      >
        {a.signOut}
      </button>
    </div>
  );
}

"use client";

import { useId, useRef, useState } from "react";

import { getDictionary, type Locale } from "@/i18n";
import { ApiError, api } from "@/lib/api";

const FIELDS = ["phone", "hours", "address", "fees", "languages", "eligibility", "closed", "other"] as const;

export function CorrectionForm({ slug, locale }: { slug: string; locale: Locale }) {
  const t = getDictionary(locale);
  const id = useId();
  const [field, setField] = useState<(typeof FIELDS)[number]>("phone");
  const [message, setMessage] = useState("");
  const [status, setStatus] = useState<"idle" | "sending" | "sent" | "error" | "limited" | "invalid">("idle");
  const messageRef = useRef<HTMLTextAreaElement>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (message.trim().length < 5) {
      setStatus("invalid");
      messageRef.current?.focus();
      return;
    }
    setStatus("sending");
    try {
      await api.reportCorrection(slug, { field, message: message.trim() });
      setStatus("sent");
      setMessage("");
    } catch (e) {
      setStatus(e instanceof ApiError && e.status === 429 ? "limited" : "error");
    }
  }

  if (status === "sent") {
    return (
      <p role="status" className="rounded-md bg-primary-soft p-3 text-primary-strong">
        {t.detail.reportThanks}
      </p>
    );
  }

  return (
    <form onSubmit={submit} noValidate className="grid gap-3">
      <div className="grid gap-1">
        <label htmlFor={`${id}-field`} className="font-medium">
          {t.detail.reportField}
        </label>
        <select
          id={`${id}-field`}
          value={field}
          onChange={(e) => setField(e.target.value as (typeof FIELDS)[number])}
          className="min-h-11 rounded-md border border-[#8a969e] bg-surface px-3"
        >
          {FIELDS.map((f) => (
            <option key={f} value={f}>
              {t.detail.reportFields[f]}
            </option>
          ))}
        </select>
      </div>
      <div className="grid gap-1">
        <label htmlFor={`${id}-msg`} className="font-medium">
          {t.detail.reportMessage}
        </label>
        <textarea
          id={`${id}-msg`}
          ref={messageRef}
          value={message}
          maxLength={2000}
          rows={3}
          onChange={(e) => setMessage(e.target.value)}
          aria-invalid={status === "invalid"}
          aria-describedby={`${id}-hint${status === "invalid" ? ` ${id}-err` : ""}`}
          className="rounded-md border border-[#8a969e] bg-surface px-3 py-2"
        />
        <p id={`${id}-hint`} className="text-sm text-ink-muted">
          {t.detail.reportMessageHint}
        </p>
        {status === "invalid" && (
          <p id={`${id}-err`} className="text-sm font-medium text-danger">
            {t.detail.reportTooShort}
          </p>
        )}
      </div>
      {(status === "error" || status === "limited") && (
        <p role="alert" className="text-danger">
          {status === "limited" ? t.detail.reportRateLimited : t.detail.reportError}
        </p>
      )}
      <button
        type="submit"
        disabled={status === "sending"}
        className="min-h-11 justify-self-start rounded-md border border-primary px-4 font-medium text-primary-strong hover:bg-primary-soft disabled:opacity-60"
      >
        {t.detail.reportSubmit}
      </button>
    </form>
  );
}

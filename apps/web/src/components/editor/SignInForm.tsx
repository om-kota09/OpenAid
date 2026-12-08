"use client";

import { useRouter } from "next/navigation";
import { useEffect, useId, useState } from "react";

import type { Locale } from "@/i18n";
import { loadAuthConfig, signIn, SignInError, type AuthConfig } from "@/lib/auth";

export function SignInForm({ locale }: { locale: Locale }) {
  const router = useRouter();
  const id = useId();
  const [cfg, setCfg] = useState<AuthConfig | null | undefined>(undefined);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [status, setStatus] = useState<"idle" | "sending" | "credentials" | "unavailable" | "missing">("idle");

  useEffect(() => {
    loadAuthConfig()
      .then(setCfg)
      .catch(() => setCfg(null));
  }, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!cfg) return;
    if (!email.trim() || !password) {
      setStatus("missing");
      return;
    }
    setStatus("sending");
    try {
      await signIn(cfg, email.trim(), password);
      router.push(`/${locale}/editor`);
    } catch (err) {
      setStatus(err instanceof SignInError && err.kind === "credentials" ? "credentials" : "unavailable");
    }
  }

  if (cfg === undefined) return <p className="text-ink-muted">Loading…</p>;
  if (cfg === null) return <p>Sign-in is not set up on this server.</p>;

  const errorText = {
    credentials: "That email and password did not match an account.",
    unavailable: "Sign-in is not responding right now. Please try again.",
    missing: "Enter your email and password.",
  } as const;

  return (
    <form onSubmit={submit} noValidate className="grid gap-4">
      <div className="grid gap-1">
        <label htmlFor={`${id}-email`} className="font-medium">
          Email
        </label>
        <input
          id={`${id}-email`}
          type="email"
          autoComplete="username"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="min-h-11 rounded-md border border-field bg-surface px-3"
        />
      </div>
      <div className="grid gap-1">
        <label htmlFor={`${id}-password`} className="font-medium">
          Password
        </label>
        <input
          id={`${id}-password`}
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="min-h-11 rounded-md border border-field bg-surface px-3"
        />
      </div>
      {(status === "credentials" || status === "unavailable" || status === "missing") && (
        <p role="alert" className="rounded-md bg-danger-soft p-3 text-danger">
          {errorText[status]}
        </p>
      )}
      <button
        type="submit"
        disabled={status === "sending"}
        className="min-h-11 rounded-md bg-primary px-6 font-semibold text-white shadow-sm hover:bg-primary-strong disabled:opacity-60"
      >
        {status === "sending" ? "Signing in…" : "Sign in"}
      </button>
      <p className="text-sm text-ink-muted">
        For OpenAid staff and volunteers who maintain listings. Your session ends when you close this tab.
      </p>
    </form>
  );
}

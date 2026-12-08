"use client";

import Link from "next/link";
import { createContext, useCallback, useContext, useEffect, useState } from "react";

import type { Locale } from "@/i18n";
import { admin, type Me } from "@/lib/admin";
import { ApiError } from "@/lib/api";
import { accessToken, clearSession, loadAuthConfig, signOut, type AuthConfig } from "@/lib/auth";

type Staff = {
  me: Me;
  /** Runs an admin call with a fresh token; a 401 sends the user back to sign-in. */
  call: <T>(fn: (token: string) => Promise<T>) => Promise<T>;
};

const StaffContext = createContext<Staff | null>(null);

export function useStaff(): Staff {
  const staff = useContext(StaffContext);
  if (!staff) throw new Error("useStaff outside StaffGate");
  return staff;
}

type State =
  | { kind: "loading" }
  | { kind: "unavailable" }
  | { kind: "signedOut" }
  | { kind: "forbidden" }
  | { kind: "error" }
  | { kind: "ready"; cfg: AuthConfig; me: Me };

export function StaffGate({ locale, children }: { locale: Locale; children: React.ReactNode }) {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;
    (async () => {
      let cfg: AuthConfig | null;
      try {
        cfg = await loadAuthConfig();
      } catch {
        if (!cancelled) setState({ kind: "error" });
        return;
      }
      if (!cfg) return !cancelled && setState({ kind: "unavailable" });
      const token = await accessToken(cfg);
      if (!token) return !cancelled && setState({ kind: "signedOut" });
      try {
        const me = await admin.me(token);
        if (!cancelled) setState({ kind: "ready", cfg, me });
      } catch (e) {
        if (cancelled) return;
        if (e instanceof ApiError && e.status === 401) {
          clearSession();
          setState({ kind: "signedOut" });
        } else if (e instanceof ApiError && e.status === 403) {
          setState({ kind: "forbidden" });
        } else {
          setState({ kind: "error" });
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const cfg = state.kind === "ready" ? state.cfg : null;
  const call = useCallback(
    async <T,>(fn: (token: string) => Promise<T>): Promise<T> => {
      const token = cfg ? await accessToken(cfg) : null;
      if (!token) {
        setState({ kind: "signedOut" });
        throw new ApiError(401, null);
      }
      try {
        return await fn(token);
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) {
          clearSession();
          setState({ kind: "signedOut" });
        }
        throw e;
      }
    },
    [cfg],
  );

  const signInHref = `/${locale}/sign-in`;
  const box = "mx-auto max-w-xl px-4 py-10";

  if (state.kind === "loading") return <p className={`${box} text-ink-muted`}>Loading…</p>;
  if (state.kind === "unavailable")
    return (
      <div className={box}>
        <h1 className="page-title">Staff tools</h1>
        <p className="mt-3">Sign-in is not set up on this server, so staff tools are unavailable.</p>
      </div>
    );
  if (state.kind === "error")
    return (
      <p role="alert" className={box}>
        Staff tools could not be loaded. Check the connection and reload the page.
      </p>
    );
  if (state.kind === "signedOut")
    return (
      <div className={box}>
        <h1 className="page-title">Staff tools</h1>
        <p className="mt-3">Please sign in to continue.</p>
        <Link
          href={signInHref}
          className="mt-4 inline-flex min-h-11 items-center press rounded-md bg-primary px-5 font-semibold text-white shadow-sm hover:bg-primary-strong"
        >
          Sign in
        </Link>
      </div>
    );
  if (state.kind === "forbidden")
    return (
      <div className={box}>
        <h1 className="page-title">No editor access</h1>
        <p className="mt-3">
          You are signed in, but this account does not have the editor role. An administrator grants it on the server.
        </p>
        <button
          type="button"
          onClick={async () => {
            await signOut(null);
            setState({ kind: "signedOut" });
          }}
          className="mt-4 min-h-11 rounded-md border border-line-strong bg-surface px-4 font-medium hover:bg-canvas"
        >
          Sign out
        </button>
      </div>
    );

  return (
    <StaffContext.Provider value={{ me: state.me, call }}>
      <div className="border-b border-line bg-primary-soft">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-1 px-4 py-2 text-sm">
          <span className="font-semibold">Staff</span>
          <Link href={`/${locale}/editor`} className="flex min-h-11 items-center underline">
            Records
          </Link>
          <Link href={`/${locale}/editor/corrections`} className="flex min-h-11 items-center underline">
            Correction reports
          </Link>
          <span className="ms-auto text-ink-muted">Signed in as {state.me.role}</span>
          <button
            type="button"
            onClick={async () => {
              await signOut(state.cfg);
              setState({ kind: "signedOut" });
            }}
            className="min-h-11 rounded-md border border-line bg-surface px-3 font-medium"
          >
            Sign out
          </button>
        </div>
      </div>
      {children}
    </StaffContext.Provider>
  );
}

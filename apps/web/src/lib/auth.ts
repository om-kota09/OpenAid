/**
 * Staff sign-in against the Supabase Auth REST API (or the API's local stand-in in
 * development, D-030). The browser never learns roles from the token: the API decides.
 *
 * The session lives in sessionStorage, so it ends when the tab closes; staff may use shared
 * computers. Access tokens are refreshed shortly before they expire.
 */
import { api, type Capabilities } from "./api";

export type AuthConfig = NonNullable<Capabilities["auth"]>;

export type StaffSession = {
  accessToken: string;
  refreshToken: string;
  expiresAt: number; // seconds since epoch
  email: string;
};

export class SignInError extends Error {
  constructor(public kind: "credentials" | "unavailable") {
    super(kind);
  }
}

// One session for staff and members: both are users of the same identity provider.
const KEY = "openaid_session";
const REFRESH_MARGIN_SECONDS = 60;

export async function loadAuthConfig(): Promise<AuthConfig | null> {
  const caps = await api.capabilities();
  return caps.accounts && caps.auth ? caps.auth : null;
}

type TokenResponse = {
  access_token: string;
  refresh_token: string;
  expires_at?: number;
  expires_in: number;
  user?: { email?: string };
};

async function post(cfg: AuthConfig, path: string, body: unknown, token?: string): Promise<Response> {
  return fetch(`${cfg.url}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(cfg.public_key ? { apikey: cfg.public_key } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(body),
    cache: "no-store",
  });
}

function store(data: TokenResponse, fallbackEmail: string): StaffSession {
  const session: StaffSession = {
    accessToken: data.access_token,
    refreshToken: data.refresh_token,
    expiresAt: data.expires_at ?? Math.floor(Date.now() / 1000) + data.expires_in,
    email: data.user?.email ?? fallbackEmail,
  };
  try {
    sessionStorage.setItem(KEY, JSON.stringify(session));
  } catch {
    // Storage blocked: the session lasts for this page only.
  }
  return session;
}

export function loadSession(): StaffSession | null {
  try {
    const raw = sessionStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as StaffSession) : null;
  } catch {
    return null;
  }
}

export function clearSession(): void {
  try {
    sessionStorage.removeItem(KEY);
  } catch {
    // nothing stored
  }
}

export async function signIn(cfg: AuthConfig, email: string, password: string): Promise<StaffSession> {
  let res: Response;
  try {
    res = await post(cfg, "/token?grant_type=password", { email, password });
  } catch {
    throw new SignInError("unavailable");
  }
  if (res.status === 400 || res.status === 401) throw new SignInError("credentials");
  if (!res.ok) throw new SignInError("unavailable");
  return store((await res.json()) as TokenResponse, email);
}

/** A valid access token, refreshed if it is about to expire; null means sign in again. */
export async function accessToken(cfg: AuthConfig): Promise<string | null> {
  const session = loadSession();
  if (!session) return null;
  if (session.expiresAt - REFRESH_MARGIN_SECONDS > Date.now() / 1000) return session.accessToken;
  try {
    const res = await post(cfg, "/token?grant_type=refresh_token", { refresh_token: session.refreshToken });
    if (!res.ok) {
      clearSession();
      return null;
    }
    return store((await res.json()) as TokenResponse, session.email).accessToken;
  } catch {
    return null;
  }
}

/**
 * Emails a one-time sign-in link (Supabase Auth "magic link"). Opening it returns to
 * `redirectTo` with the session in the URL fragment; completeSignInFromUrl() stores it.
 * New members are created on first sign-in; roles are still assigned only on the server.
 */
export async function requestEmailLink(cfg: AuthConfig, email: string, redirectTo: string): Promise<void> {
  let res: Response;
  try {
    res = await post(cfg, `/otp?redirect_to=${encodeURIComponent(redirectTo)}`, { email, create_user: true });
  } catch {
    throw new SignInError("unavailable");
  }
  if (res.status === 400 || res.status === 422) throw new SignInError("credentials");
  if (!res.ok) throw new SignInError("unavailable");
}

function emailFromToken(token: string): string {
  try {
    const payload = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    return typeof payload.email === "string" ? payload.email : "";
  } catch {
    return "";
  }
}

/** Reads a session from the sign-in link's URL fragment, stores it and removes it from the URL. */
export function completeSignInFromUrl(): StaffSession | null {
  const hash = new URLSearchParams(window.location.hash.replace(/^#/, ""));
  const access = hash.get("access_token");
  const refresh = hash.get("refresh_token");
  // Tokens never stay in the address bar or history.
  window.history.replaceState(null, "", window.location.pathname + window.location.search);
  if (!access || !refresh) return null;
  const expiresAt = Number(hash.get("expires_at")) || undefined;
  return store(
    {
      access_token: access,
      refresh_token: refresh,
      expires_at: expiresAt,
      expires_in: Number(hash.get("expires_in")) || 3600,
      user: { email: emailFromToken(access) },
    },
    "",
  );
}

export async function signOut(cfg: AuthConfig | null): Promise<void> {
  const session = loadSession();
  clearSession();
  if (cfg && session) {
    try {
      await post(cfg, "/logout", {}, session.accessToken);
    } catch {
      // Local session is already gone; the provider revokes on its own schedule.
    }
  }
}

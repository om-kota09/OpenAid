import { NextResponse, type NextRequest } from "next/server";

import { LOCALE_COOKIE, defaultLocale, isLocale } from "@/i18n";
import { trustedForwardedFor } from "@/lib/forwarded";
import { stagingAuthorized } from "@/lib/stagingAuth";

export function middleware(request: NextRequest) {
  // Cloud Run's startup check sends no credentials, and this answer says only whether the database
  // responds, so it stays open even on a gated preview.
  if (request.nextUrl.pathname === "/api/health/ready") return NextResponse.next();

  // Private staging previews: every page and the /api proxy sit behind the gate when it is configured.
  const gate = process.env.STAGING_BASIC_AUTH;
  if (!stagingAuthorized(gate, request.headers.get("authorization"))) {
    return new NextResponse("Authentication required", {
      status: 401,
      headers: { "WWW-Authenticate": 'Basic realm="OpenAid staging", charset="UTF-8"', "X-Robots-Tag": "noindex" },
    });
  }

  const { pathname } = request.nextUrl;
  if (pathname.startsWith("/api/") || pathname === "/api") {
    // The API keys rate limits on the last X-Forwarded-For entry; make sure the client can't pick it.
    const headers = new Headers(request.headers);
    const trusted = trustedForwardedFor(
      headers.get("x-forwarded-for"),
      Number(process.env.WEB_TRUSTED_PROXY_HOPS ?? 0),
    );
    if (trusted) headers.set("x-forwarded-for", trusted);
    else headers.delete("x-forwarded-for");
    return withNoIndex(NextResponse.next({ request: { headers } }), gate);
  }
  if (/\.[^/]+$/.test(pathname)) return withNoIndex(NextResponse.next(), gate);

  const first = pathname.split("/")[1];
  if (isLocale(first)) {
    const response = NextResponse.next();
    // Remember the interface language only; no identity is involved.
    if (request.cookies.get(LOCALE_COOKIE)?.value !== first) {
      response.cookies.set(LOCALE_COOKIE, first, { path: "/", sameSite: "lax", maxAge: 60 * 60 * 24 * 365 });
    }
    return withNoIndex(response, gate);
  }
  const cookie = request.cookies.get(LOCALE_COOKIE)?.value;
  const accept = request.headers.get("accept-language") ?? "";
  const preferred = accept.trim().slice(0, 2).toLowerCase();
  const locale = isLocale(cookie) ? cookie : isLocale(preferred) ? preferred : defaultLocale;
  const url = request.nextUrl.clone();
  url.pathname = `/${locale}${pathname === "/" ? "" : pathname}`;
  return withNoIndex(NextResponse.redirect(url), gate);
}

function withNoIndex(response: NextResponse, gate: string | undefined) {
  if (gate) response.headers.set("X-Robots-Tag", "noindex");
  return response;
}

export const config = {
  // Node.js runtime so STAGING_BASIC_AUTH is read when the server starts, not inlined at build time.
  runtime: "nodejs",
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};

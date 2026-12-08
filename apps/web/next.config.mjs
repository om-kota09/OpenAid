const apiOrigin = process.env.API_ORIGIN ?? "http://127.0.0.1:8000";
const dev = process.env.NODE_ENV !== "production";

// What the browser may load. The API is reached through the same-origin /api proxy; the only
// outside hosts are the sign-in provider (Supabase Auth REST calls) and OpenStreetMap map tiles,
// which load only after the person asks for a map. Next.js injects inline scripts and styles,
// hence 'unsafe-inline' (no nonce support without dynamic rendering of every script);
// the dev server also needs eval and a websocket for hot reload.
const contentSecurityPolicy = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${dev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: https://tile.openstreetmap.org",
  `connect-src 'self' https://*.supabase.co${dev ? " ws:" : ""}`,
  "font-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: contentSecurityPolicy },
  // Browsers ignore this over plain http, so it is safe locally and enforces https once deployed.
  { key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "no-referrer" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Permissions-Policy", value: "geolocation=(), camera=(), microphone=()" },
];

/** @type {import("next").NextConfig} */
const nextConfig = {
  poweredByHeader: false,
  // Same-origin proxy to FastAPI. Business logic stays in the API; nothing is duplicated here.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiOrigin}/:path*` }];
  },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;

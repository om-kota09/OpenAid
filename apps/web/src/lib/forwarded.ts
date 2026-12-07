/**
 * The /api proxy forwards an incoming X-Forwarded-For header unchanged and only adds the socket
 * address when the header is absent, so a client could otherwise choose its own rate-limit key.
 * Keep only the address recorded by the nearest trusted proxy; with no trusted proxies (or a chain
 * shorter than expected) drop the header so the proxy records the real socket address.
 */
export function trustedForwardedFor(header: string | null, trustedHops: number): string | null {
  if (!Number.isInteger(trustedHops) || trustedHops <= 0) return null;
  const chain = (header ?? "")
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean);
  return chain.length >= trustedHops ? chain[chain.length - trustedHops] : null;
}

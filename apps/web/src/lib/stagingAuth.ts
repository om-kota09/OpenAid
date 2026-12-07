import { createHash, timingSafeEqual } from "node:crypto";

/**
 * Optional HTTP Basic protection for private staging previews.
 * `expected` is the STAGING_BASIC_AUTH value ("user:password"); when it is empty the gate is off.
 * Both sides are hashed first so the comparison is constant-time regardless of length.
 */
export function stagingAuthorized(expected: string | undefined, authorization: string | null): boolean {
  if (!expected) return true;
  if (!authorization?.startsWith("Basic ")) return false;
  let given: string;
  try {
    given = atob(authorization.slice("Basic ".length).trim());
  } catch {
    return false;
  }
  const digest = (value: string) => createHash("sha256").update(value).digest();
  return timingSafeEqual(digest(given), digest(expected));
}

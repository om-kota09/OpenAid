/**
 * A tel: link for a listed phone number. Providers write extensions as "x8837", "x 103" or
 * ", ext. 300"; joining every digit would dial a different number, so the extension goes after a
 * comma, which phones dial once the call connects.
 */
export function telHref(phone: string): string {
  const [main, ext] = phone.split(/\s*(?:,\s*)?(?:ext\.?|x)\s*(?=\d)/i);
  const number = main.replace(/[^\d+]/g, "");
  const extension = ext?.replace(/\D/g, "");
  return `tel:${number}${extension ? `,${extension}` : ""}`;
}

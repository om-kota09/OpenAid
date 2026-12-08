import type { MetadataRoute } from "next";

import { locales } from "@/i18n";
import { api } from "@/lib/api";

export const dynamic = "force-dynamic";

const PAGES = ["", "/resources", "/get-help", "/ask", "/about", "/privacy", "/terms"];
const PAGE_SIZE = 50;

/** Public pages and every published listing, in each language. Empty until SITE_URL is set. */
export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const site = process.env.SITE_URL?.replace(/\/$/, "");
  if (!site || process.env.STAGING_BASIC_AUTH) return [];

  const listings: { slug: string; checked: string | null }[] = [];
  try {
    for (let page = 1; page <= 20; page++) {
      const res = await api.search({ page, page_size: PAGE_SIZE, include_unknown: true, sort: "relevance" });
      listings.push(...res.items.map((item) => ({ slug: item.slug, checked: item.checked_at ?? null })));
      if (page * PAGE_SIZE >= res.total) break;
    }
  } catch {
    // The API is down: list the fixed pages only rather than failing the whole sitemap.
  }

  return locales.flatMap((locale) => [
    ...PAGES.map((path) => ({ url: `${site}/${locale}${path}` })),
    ...listings.map((l) => ({
      url: `${site}/${locale}/resources/${l.slug}`,
      ...(l.checked ? { lastModified: l.checked } : {}),
    })),
  ]);
}

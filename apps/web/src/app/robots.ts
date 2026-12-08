import type { MetadataRoute } from "next";

// Read at request time: the same image runs as a private preview and as the public site.
export const dynamic = "force-dynamic";

/** Search engines may index the directory, never private or staff pages. */
export default function robots(): MetadataRoute.Robots {
  const site = process.env.SITE_URL;
  // A password-protected preview, or a deployment that does not know its public address, is not indexed.
  if (process.env.STAGING_BASIC_AUTH || !site) return { rules: { userAgent: "*", disallow: "/" } };
  return {
    rules: {
      userAgent: "*",
      allow: "/",
      disallow: ["/api/", "/*/account", "/*/editor", "/*/sign-in", "/*/auth/", "/*/plan"],
    },
    sitemap: `${site.replace(/\/$/, "")}/sitemap.xml`,
  };
}

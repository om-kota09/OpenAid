"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

/** Main navigation. The link for the page you are on is marked with aria-current. */
export function SiteNav({ label, links }: { label: string; links: [href: string, label: string][] }) {
  const pathname = usePathname() ?? "";
  return (
    <nav
      aria-label={label}
      className="-mx-1 flex items-center gap-0.5 overflow-x-auto px-1 [scrollbar-width:none] sm:gap-1 [&::-webkit-scrollbar]:hidden"
    >
      {links.map(([href, text]) => {
        const current = pathname === href || pathname.startsWith(`${href}/`);
        return (
          <Link
            key={href}
            href={href}
            aria-current={current ? "page" : undefined}
            className={`relative flex min-h-11 shrink-0 items-center rounded-md px-3 text-[0.9375rem] font-medium whitespace-nowrap ${
              current ? "bg-primary-soft text-primary-strong" : "text-ink hover:bg-canvas hover:text-primary-strong"
            }`}
          >
            {text}
          </Link>
        );
      })}
    </nav>
  );
}

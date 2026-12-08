"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { UserIcon } from "./Icons";

/** Account sits beside the language menu, apart from the four ways to find help. */
export function AccountLink({ locale, label }: { locale: string; label: string }) {
  const href = `/${locale}/account`;
  const current = (usePathname() ?? "").startsWith(href);
  return (
    <Link
      href={href}
      aria-current={current ? "page" : undefined}
      className={`flex min-h-11 min-w-11 items-center justify-center gap-2 rounded-md px-2.5 text-[0.9375rem] font-medium sm:px-3 ${
        current ? "bg-primary-soft text-primary-strong" : "text-ink hover:bg-canvas hover:text-primary-strong"
      }`}
    >
      <UserIcon />
      <span className="sr-only sm:not-sr-only">{label}</span>
    </Link>
  );
}

"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useId, useRef, useState } from "react";

import { localeNames, locales, type Locale } from "@/i18n";

function GlobeIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 20 20" fill="none" className="size-[18px]">
      <circle cx="10" cy="10" r="7.25" stroke="currentColor" strokeWidth="1.5" />
      <path
        d="M2.75 10h14.5M10 2.75c2 2.1 3 4.5 3 7.25s-1 5.15-3 7.25c-2-2.1-3-4.5-3-7.25s1-5.15 3-7.25Z"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function Menu({ locale, label, query }: { locale: Locale; label: string; query: string }) {
  const pathname = usePathname() ?? `/${locale}`;
  const rest = pathname.split("/").slice(2).join("/");
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const listId = useId();

  useEffect(() => {
    if (!open) return;
    function onPointer(e: PointerEvent) {
      if (!root.current?.contains(e.target as Node)) setOpen(false);
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") {
        setOpen(false);
        button.current?.focus();
      }
    }
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div ref={root} className="relative">
      <button
        ref={button}
        type="button"
        aria-expanded={open}
        aria-controls={listId}
        onClick={() => setOpen((v) => !v)}
        className="flex min-h-11 items-center gap-2 rounded-md border border-line bg-surface px-3 text-[0.9375rem] font-medium hover:border-line-strong hover:bg-canvas"
      >
        <GlobeIcon />
        <span className="sr-only">{label}: </span>
        <span lang={locale}>{localeNames[locale]}</span>
        <svg
          aria-hidden="true"
          viewBox="0 0 12 12"
          className={`size-3 transition-transform duration-200 ${open ? "rotate-180" : ""}`}
        >
          <path d="m3 4.5 3 3 3-3" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        </svg>
      </button>
      <div
        id={listId}
        role="group"
        aria-label={label}
        hidden={!open}
        className="lang-menu card absolute end-0 top-full z-40 mt-2 grid w-44 gap-0.5 p-1.5 shadow-[var(--shadow-raised)]"
      >
        {locales.map((l) => (
          <Link
            key={l}
            href={`/${l}${rest ? `/${rest}` : ""}${query}`}
            lang={l}
            hrefLang={l}
            aria-current={l === locale ? "true" : undefined}
            onClick={() => setOpen(false)}
            className={`flex min-h-11 items-center justify-between rounded-md px-3 text-[0.9375rem] ${
              l === locale ? "bg-primary-soft font-semibold text-primary-strong" : "hover:bg-canvas"
            }`}
          >
            {localeNames[l]}
            {l === locale && (
              <svg aria-hidden="true" viewBox="0 0 16 16" className="size-4">
                <path
                  d="m3.5 8.5 3 3 6-7"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.75"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            )}
          </Link>
        ))}
      </div>
    </div>
  );
}

function MenuWithQuery(props: { locale: Locale; label: string }) {
  const search = useSearchParams()?.toString();
  return <Menu {...props} query={search ? `?${search}` : ""} />;
}

export function LanguageSwitcher({ locale, label }: { locale: Locale; label: string }) {
  return (
    <Suspense fallback={<Menu locale={locale} label={label} query="" />}>
      <MenuWithQuery locale={locale} label={label} />
    </Suspense>
  );
}

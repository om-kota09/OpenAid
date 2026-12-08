"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

const FADE = "1.5rem";

/**
 * Main navigation. The link for the page you are on is marked with aria-current.
 * On narrow screens the row scrolls sideways: the side with hidden links fades out so the row
 * reads as scrollable, and the current page's link is scrolled into view.
 */
export function SiteNav({ label, links }: { label: string; links: [href: string, label: string][] }) {
  const pathname = usePathname() ?? "";
  const ref = useRef<HTMLElement>(null);
  const [hidden, setHidden] = useState({ left: false, right: false });

  useEffect(() => {
    const nav = ref.current;
    if (!nav) return;
    const update = () => {
      // scrollLeft runs negative in right-to-left pages, so measure from both edges.
      const max = nav.scrollWidth - nav.clientWidth;
      const fromStart = Math.abs(nav.scrollLeft);
      const rtl = getComputedStyle(nav).direction === "rtl";
      const startHidden = fromStart > 1;
      const endHidden = max - fromStart > 1;
      const next = rtl ? { left: endHidden, right: startHidden } : { left: startHidden, right: endHidden };
      setHidden((prev) => (prev.left === next.left && prev.right === next.right ? prev : next));
    };
    const current = nav.querySelector<HTMLElement>('[aria-current="page"]');
    if (current && nav.scrollWidth > nav.clientWidth) {
      current.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
    update();
    nav.addEventListener("scroll", update, { passive: true });
    const observer = new ResizeObserver(update);
    observer.observe(nav);
    return () => {
      nav.removeEventListener("scroll", update);
      observer.disconnect();
    };
  }, [pathname]);

  const mask =
    hidden.left || hidden.right
      ? `linear-gradient(to right, ${hidden.left ? `transparent, #000 ${FADE}` : "#000"}, ${
          hidden.right ? `#000 calc(100% - ${FADE}), transparent` : "#000"
        })`
      : undefined;

  return (
    <nav
      ref={ref}
      aria-label={label}
      style={mask ? { maskImage: mask, WebkitMaskImage: mask } : undefined}
      className="-mx-1 flex items-center gap-0.5 overflow-x-auto px-1 [scrollbar-width:none] sm:gap-1 [&::-webkit-scrollbar]:hidden"
    >
      {links.map(([href, text]) => {
        const current = pathname === href || pathname.startsWith(`${href}/`);
        return (
          <Link
            key={href}
            href={href}
            aria-current={current ? "page" : undefined}
            className={`relative flex min-h-11 shrink-0 items-center rounded-md px-2.5 text-[0.9375rem] font-medium whitespace-nowrap sm:px-3 ${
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

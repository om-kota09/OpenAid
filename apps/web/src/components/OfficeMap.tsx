"use client";

import { useEffect, useRef, useState } from "react";

import { getDictionary, type Locale } from "@/i18n";

import { PinIcon } from "./Icons";

export type OfficePoint = { lat: number; lon: number; label: string | null; n?: number };

const TILE = 256;
const MIN_ZOOM = 4;
const MAX_ZOOM = 14; // street level, enough to place one office
const PAD = 28; // keeps markers off the edge
// OpenStreetMap's standard tiles: free, no key, attribution required (D-038).
const TILE_URL = (z: number, x: number, y: number) => `https://tile.openstreetmap.org/${z}/${x}/${y}.png`;

/** Web Mercator: world pixel coordinates at a zoom level. */
export function project(lat: number, lon: number, zoom: number): [number, number] {
  const scale = TILE * 2 ** zoom;
  const s = Math.sin((Math.max(-85, Math.min(85, lat)) * Math.PI) / 180);
  const x = ((lon + 180) / 360) * scale;
  const y = (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * scale;
  return [x, y];
}

/** The closest zoom that fits every point in a width × height box, and the box's top-left pixel. */
export function fit(points: OfficePoint[], width: number, height: number) {
  let zoom = MAX_ZOOM;
  for (; zoom > MIN_ZOOM; zoom--) {
    const xy = points.map((p) => project(p.lat, p.lon, zoom));
    const xs = xy.map((p) => p[0]);
    const ys = xy.map((p) => p[1]);
    if (Math.max(...xs) - Math.min(...xs) <= width - 2 * PAD && Math.max(...ys) - Math.min(...ys) <= height - 2 * PAD)
      break;
  }
  const xy = points.map((p) => project(p.lat, p.lon, zoom));
  const cx = (Math.max(...xy.map((p) => p[0])) + Math.min(...xy.map((p) => p[0]))) / 2;
  const cy = (Math.max(...xy.map((p) => p[1])) + Math.min(...xy.map((p) => p[1]))) / 2;
  return { zoom, left: cx - width / 2, top: cy - height / 2 };
}

/**
 * A still map of office points. Nothing is fetched from the tile server until the person
 * opens it, and the page's address is never sent (only our origin, as the tile policy asks).
 * The listing text stays the accessible source; markers carry the same numbers as the list.
 */
export function OfficeMap({
  points,
  locale,
  note,
  onToggle,
}: {
  points: OfficePoint[];
  locale: Locale;
  /** Caption under the map; null when the page already says it next to the map. */
  note?: string | null;
  onToggle?: (open: boolean) => void;
}) {
  const t = getDictionary(locale);
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(600);
  const height = 320;

  useEffect(() => {
    if (!open || !box.current) return;
    const el = box.current;
    const measure = () => setWidth(Math.max(200, Math.round(el.clientWidth)));
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, [open]);

  if (points.length === 0) return null;

  const { zoom, ...view } = fit(points, width, height);
  const tiles: { x: number; y: number }[] = [];
  const max = 2 ** zoom;
  for (let y = Math.floor(view.top / TILE); y * TILE < view.top + height; y++)
    for (let x = Math.floor(view.left / TILE); x * TILE < view.left + width; x++)
      if (y >= 0 && y < max) tiles.push({ x, y });

  return (
    <div className="no-print grid gap-2">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <button
          type="button"
          aria-expanded={open}
          onClick={() => {
            setOpen(!open);
            onToggle?.(!open);
          }}
          className="inline-flex min-h-11 items-center gap-2 rounded-md border border-line-strong bg-surface px-4 font-medium text-ink hover:border-ink-muted hover:bg-canvas"
        >
          <PinIcon className="size-4 text-primary-strong" />
          {open ? t.map.hide : t.map.show}
        </button>
        {!open && <p className="text-sm text-ink-muted">{t.map.privacy}</p>}
      </div>
      {open && (
        <figure className="grid gap-2">
          <div
            ref={box}
            dir="ltr"
            className="relative w-full overflow-hidden rounded-[var(--radius-card)] border border-line bg-canvas"
            style={{ height }}
          >
            {/* The picture and the attribution link are siblings: a link may not sit inside an image. */}
            <div role="img" aria-label={t.map.label(points.length)} className="absolute inset-0">
              {tiles.map(({ x, y }) => (
                // eslint-disable-next-line @next/next/no-img-element -- third-party tiles, no optimizer
                <img
                  key={`${x}-${y}`}
                  src={TILE_URL(zoom, ((x % max) + max) % max, y)}
                  alt=""
                  width={TILE}
                  height={TILE}
                  loading="lazy"
                  referrerPolicy="origin"
                  draggable={false}
                  className="absolute max-w-none select-none"
                  style={{ left: x * TILE - view.left, top: y * TILE - view.top }}
                />
              ))}
              {points.map((p, i) => {
                const [x, y] = project(p.lat, p.lon, zoom);
                return (
                  <span
                    key={i}
                    aria-hidden="true"
                    title={p.label ?? undefined}
                    className="absolute flex size-7 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border-2 border-white bg-primary-strong text-sm font-bold text-white shadow"
                    style={{ left: x - view.left, top: y - view.top }}
                  >
                    {p.n ?? i + 1}
                  </span>
                );
              })}
            </div>
            <a
              href="https://www.openstreetmap.org/copyright"
              rel="noopener noreferrer"
              target="_blank"
              className="absolute bottom-0 right-0 bg-white/90 px-1.5 text-xs text-ink underline"
            >
              © {t.map.attribution}
            </a>
          </div>
          {note !== null && <figcaption className="text-sm text-ink-muted">{note ?? t.map.coverage}</figcaption>}
        </figure>
      )}
    </div>
  );
}

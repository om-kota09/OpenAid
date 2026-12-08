"use client";

import { en } from "@/i18n/en";
import { getInfo } from "@/i18n/info";

// Replaces the root layout when it fails, so it brings its own <html> and plain styles.
export default function GlobalError({ reset }: { error: Error; reset: () => void }) {
  const t = getInfo("en").error;
  const es = getInfo("es").error;
  return (
    <html lang="en">
      <body style={{ fontFamily: "system-ui, sans-serif", maxWidth: "40rem", margin: "3rem auto", padding: "0 1rem" }}>
        <h1>{en.meta.title}</h1>
        <p>{t.body}</p>
        <p lang="es">{es.body}</p>
        <button type="button" onClick={reset} style={{ minHeight: "44px", padding: "0 1.25rem" }}>
          {t.retry} / {es.retry}
        </button>
      </body>
    </html>
  );
}

import Link from "next/link";

import { en } from "@/i18n/en";
import { es } from "@/i18n/es";

// not-found cannot read route params, so it is shown in both launch languages.
export default function NotFound() {
  return (
    <div className="mx-auto grid max-w-3xl gap-8 px-4 py-14">
      {[
        { t: en, lang: "en" },
        { t: es, lang: "es" },
      ].map(({ t, lang }) => (
        <section key={lang} lang={lang} className="grid gap-2">
          <h1 className="text-2xl font-bold">{t.notFound.title}</h1>
          <p>{t.notFound.body}</p>
          <Link
            href={`/${lang}/resources`}
            className="flex min-h-11 items-center justify-self-start font-medium text-primary-strong underline underline-offset-4"
          >
            {t.notFound.home}
          </Link>
        </section>
      ))}
    </div>
  );
}

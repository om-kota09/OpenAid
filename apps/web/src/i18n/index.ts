import { ar } from "./ar";
import { en, type Dictionary } from "./en";
import { es } from "./es";
import { fr } from "./fr";

export const locales = ["en", "es", "fr", "ar"] as const;
/** Locales shown with a visible "preview translation" notice. */
export const previewLocales: readonly Locale[] = ["fr", "ar"];
export type Locale = (typeof locales)[number];
export const defaultLocale: Locale = "en";
export const LOCALE_COOKIE = "openaid_locale";

const dictionaries: Record<Locale, Dictionary> = { en, es, fr, ar };

export function isLocale(value: string | undefined): value is Locale {
  return !!value && (locales as readonly string[]).includes(value);
}

export function getDictionary(locale: Locale): Dictionary {
  return dictionaries[locale];
}

export function localeDir(locale: Locale): "ltr" | "rtl" {
  return locale === "ar" ? "rtl" : "ltr";
}

export const localeNames: Record<Locale, string> = { en: "English", es: "Español", fr: "Français", ar: "العربية" };

export function languageName(code: string, locale: Locale): string {
  try {
    const name = new Intl.DisplayNames([locale], { type: "language" }).of(code);
    return name ? name.charAt(0).toLocaleUpperCase(locale) + name.slice(1) : code;
  } catch {
    return code;
  }
}

export function formatDate(iso: string, locale: Locale): string {
  return new Intl.DateTimeFormat(`${locale}-US`, {
    year: "numeric",
    month: "long",
    day: "numeric",
    timeZone: "America/Chicago",
  }).format(new Date(iso));
}

const COUNTY_NAMES: Record<string, Record<Locale, string>> = {
  "IL-cook": { en: "Cook County", es: "el condado de Cook", fr: "le comté de Cook", ar: "مقاطعة Cook" },
  "IL-dupage": { en: "DuPage County", es: "el condado de DuPage", fr: "le comté de DuPage", ar: "مقاطعة DuPage" },
  "IL-kane": { en: "Kane County", es: "el condado de Kane", fr: "le comté de Kane", ar: "مقاطعة Kane" },
  "IL-will": { en: "Will County", es: "el condado de Will", fr: "le comté de Will", ar: "مقاطعة Will" },
  "IL-kendall": { en: "Kendall County", es: "el condado de Kendall", fr: "le comté de Kendall", ar: "مقاطعة Kendall" },
  "IL-lake": { en: "Lake County", es: "el condado de Lake", fr: "le comté de Lake", ar: "مقاطعة Lake" },
  IL: { en: "Illinois (statewide)", es: "todo Illinois", fr: "tout l'Illinois", ar: "ولاية إلينوي بأكملها" },
  US: { en: "Nationwide", es: "todo el país", fr: "tout le pays", ar: "على مستوى البلاد" },
};

export function areaName(code: string, locale: Locale): string {
  return COUNTY_NAMES[code]?.[locale] ?? code;
}

/** Area name for use at the start of a line or in a list: "Condado de Kane", "Comté de Kane". */
export function countyLabel(code: string, locale: Locale): string {
  const name = areaName(code, locale).replace(/^(el|le) (condado|comté)/, "$2");
  return name.charAt(0).toLocaleUpperCase(locale) + name.slice(1);
}

/** Locale-aware list: "English, Spanish" / "الإنجليزية، الإسبانية". */
export function formatList(items: string[], locale: Locale): string {
  try {
    return new Intl.ListFormat(locale, { style: "short", type: "unit" }).format(items);
  } catch {
    return items.join(", ");
  }
}

/** "3.2 mi" / "3,2 mi" / "٣٫٢ ميل": straight-line distances, in miles as in the source data. */
export function formatMiles(miles: number, locale: Locale): string {
  try {
    return new Intl.NumberFormat(locale, { style: "unit", unit: "mile", maximumFractionDigits: 1 }).format(miles);
  } catch {
    return `${miles.toFixed(1)} mi`;
  }
}

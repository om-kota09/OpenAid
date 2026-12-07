import type { Reason, ResultCard } from "@/lib/api";
import { areaName, formatDate, languageName, type Locale } from "@/i18n";
import type { Dictionary } from "@/i18n/en";

export function reasonText(r: Reason, t: Dictionary, locale: Locale): string {
  const v = r.value ?? "";
  switch (r.code) {
    case "serves_county":
      return t.reasons.serves_county(areaName(v, locale));
    case "language_listed":
      return t.reasons.language_listed(languageName(v, locale));
    case "mode_available":
      return t.reasons.mode_available(t.modes[v as keyof typeof t.modes] ?? v);
    case "fee_matches":
      return t.reasons.fee_matches(t.fees[v as keyof typeof t.fees] ?? v);
    case "category":
      return t.reasons.category(t.categories[v as keyof typeof t.categories] ?? v);
    default:
      return t.reasons[r.code]();
  }
}

export function checkedLabel(card: Pick<ResultCard, "checked_at">, t: Dictionary, locale: Locale) {
  return card.checked_at ? t.results.checked(formatDate(card.checked_at, locale)) : t.results.notChecked;
}

export function FeeBadge({ fee, t }: { fee: ResultCard["fee_status"]; t: Dictionary }) {
  const tone =
    fee === "free"
      ? "bg-primary-soft text-primary-strong border-[#b7ddd8]"
      : fee === "unknown"
        ? "bg-surface text-ink-muted border-dashed border-[#8a969e]"
        : "bg-canvas text-ink border-line";
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-sm font-medium ${tone}`}>
      {t.fees[fee]}
    </span>
  );
}

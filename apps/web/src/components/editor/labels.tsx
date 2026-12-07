const STATE_LABELS: Record<string, string> = {
  needs_recheck: "Needs recheck",
  unreviewed: "Unreviewed",
  source_checked: "Source checked",
  human_reviewed: "Reviewed by a person",
  published: "Published",
  draft: "Draft",
  archived: "Withdrawn",
};

const ATTENTION = new Set(["needs_recheck", "unreviewed", "draft", "archived"]);

export function stateLabel(value: string): string {
  return STATE_LABELS[value] ?? value;
}

export function StateBadge({ value }: { value: string }) {
  const tone = ATTENTION.has(value) ? "bg-caution-soft text-caution" : "bg-primary-soft text-primary-strong";
  return <span className={`rounded-full px-2 py-0.5 font-medium ${tone}`}>{stateLabel(value)}</span>;
}

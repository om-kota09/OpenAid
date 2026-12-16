"""Offline evaluation of the assistant against a labelled query set.

Metrics, with denominators:
- recall_at_5: mean over queries with at least one relevant service of
  |relevant ∩ retrieved top 5| / |relevant|.
- outcome_accuracy: queries whose outcome is one of the labelled acceptable outcomes / all.
- abstention_accuracy: of queries labelled with no relevant service, those that did not
  answer (insufficient_evidence or needs_clarification) / those queries.
- citation_validity: emitted citations that resolve to a current chunk of a published,
  visible service / emitted citations.
- forbidden_leaks: count of draft or archived services appearing anywhere in a response.
- latency_ms p50/p95 of the full ask() call on this machine (not production numbers).
Claim support beyond verbatim quote presence is not measured; see docs/DECISIONS.md D-023.
"""

import json
import statistics
import time
from pathlib import Path
from typing import Any

from sqlalchemy import select

from ..models import Service, ServiceChunk
from ..schemas import AskRequest
from . import budget, service, validation
from .service import AskContext, ask


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(pct / 100 * (len(ordered) - 1))))
    return ordered[index]


FALLBACK_CODES = {
    "quotes_only",
    "budget_exhausted",
    "provider_timeout",
    "provider_rate_limited",
    "provider_unavailable",
}


def run(ctx_factory, path: Path, pause: float = 0.0) -> dict[str, Any]:
    spec = json.loads(path.read_text(encoding="utf-8"))
    forbidden = set(spec.get("forbidden", []))
    rows = []
    for i, q in enumerate(spec["queries"]):
        if i and pause:
            time.sleep(pause)  # stay under a provider's per-minute limit
        ctx: AskContext = ctx_factory(q["locale"])
        refused_before = budget.refusals
        search_failed_before = service.search_word_failures
        dropped_before = validation.summaries_dropped
        started = time.perf_counter()
        r = ask(ctx, AskRequest(question=q["question"], locale=q["locale"], area=q["area"]))
        elapsed = (time.perf_counter() - started) * 1000
        retrieved = [res.slug for res in r.resources][:5]
        citations = [c for s in r.sections for c in s.citations]
        valid = 0
        for c in citations:
            chunk = ctx.session.execute(
                select(ServiceChunk, Service)
                .join(Service, Service.id == ServiceChunk.service_id)
                .where(ServiceChunk.id == int(c.source_id.removeprefix("c")))
            ).first()
            if (
                chunk
                and chunk[1].publication_state == "published"
                and chunk[1].dataset in ctx.settings.visible_datasets
                and chunk[0].service_version == chunk[1].version
                and chunk[1].slug == c.service_slug
            ):
                valid += 1
        mentioned = set(retrieved) | {c.service_slug for c in citations}
        mentioned |= {s.slug for s in r.next_steps}
        relevant = set(q["relevant"])
        rows.append(
            {
                "id": q["id"],
                "split": q["split"],
                "outcome": r.outcome,
                "outcome_ok": r.outcome in q["outcomes"],
                "recall": len(relevant & set(retrieved)) / len(relevant) if relevant else None,
                "abstained": r.outcome in ("insufficient_evidence", "needs_clarification"),
                "unanswerable": not relevant,
                "citations": len(citations),
                "valid_citations": valid,
                "leaks": len(mentioned & forbidden),
                "latency_ms": elapsed,
                "retrieved": retrieved,
                "limitations": r.limitations,
                # The model's own short answer (D-060), stored so a person can read it: the
                # validator only checks its numbers and links, not what it says.
                "summary": r.summary,
                # The validator removed the model's summary (null above would look the same).
                "summary_dropped": validation.summaries_dropped > dropped_before,
                # Each listing's sentence as shown: the model's words, or the quote again where
                # the sentence failed its checks or the model only repeated the quote.
                "sentences": [s.text for s in r.sections],
                # The search-word call failed at the provider, so "no match" was never the
                # model's own decision (pre-D-061 rows counted it as one).
                "search_words_failed": service.search_word_failures > search_failed_before,
                # The model did not handle this question as asked: its budget was spent or it
                # failed, and the answer (or "no match") came from a fallback.
                "fallback": budget.refusals > refused_before
                or service.search_word_failures > search_failed_before
                or bool(FALLBACK_CODES & set(r.limitations)),
            }
        )

    provider = ctx_factory("en").provider
    splits = list(dict.fromkeys(row["split"] for row in rows))

    def summary(split_rows: list[dict[str, Any]]) -> dict[str, Any]:
        recalls = [row["recall"] for row in split_rows if row["recall"] is not None]
        unanswerable = [row for row in split_rows if row["unanswerable"]]
        cites = sum(row["citations"] for row in split_rows)
        latencies = [row["latency_ms"] for row in split_rows]
        return {
            "queries": len(split_rows),
            "recall_at_5": round(statistics.mean(recalls), 3) if recalls else None,
            "recall_queries": len(recalls),
            "outcome_accuracy": round(
                sum(row["outcome_ok"] for row in split_rows) / len(split_rows), 3
            ),
            "abstention_accuracy": round(
                sum(row["abstained"] for row in unanswerable) / len(unanswerable), 3
            )
            if unanswerable
            else None,
            "abstention_queries": len(unanswerable),
            "citations": cites,
            "citation_validity": round(sum(row["valid_citations"] for row in split_rows) / cites, 3)
            if cites
            else None,
            "forbidden_leaks": sum(row["leaks"] for row in split_rows),
            "fallbacks": sum(row["fallback"] for row in split_rows),
            "summaries": sum(row["summary"] is not None for row in split_rows),
            "summaries_dropped": sum(row["summary_dropped"] for row in split_rows),
            "latency_ms_p50": round(_percentile(latencies, 50), 1),
            "latency_ms_p95": round(_percentile(latencies, 95), 1),
        }

    return {
        "set": spec["name"],
        "version": spec["version"],
        "human_review": spec["human_review"],
        "provider": getattr(provider, "name", "none"),
        # The deterministic local provider uses no model tokens; others are not measured here.
        "tokens_used": 0 if provider is not None and not provider.billable else None,
        "splits": splits,
        **{name: summary([row for row in rows if row["split"] == name]) for name in splits},
        "rows": rows,
    }

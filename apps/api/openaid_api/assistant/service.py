"""Orchestrates one assistant answer: clarify, retrieve, generate, validate, resolve.

Order (docs/DECISIONS.md D-023):
1. Area from the request or a place named in the question; unknown places ask for a county.
2. Retrieval over published, in-area chunks. Nothing relevant: honest abstention.
3. Short questions that span several needs ask which need is meant.
4. Provider call, with a budget reservation first when the provider is billable.
5. Validation; at most one repair attempt; otherwise the retrieved services are shown
   without an answer. Provider failures return the same services with a limitation.
6. Source IDs are resolved to services and sources by the backend, never by the provider.
"""

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session, selectinload

from ..config import Settings
from ..geo import LAUNCH_COUNTIES, ResolvedArea, UnknownArea, ZipNotSupported, resolve_area
from ..models import Service, ServiceSource
from ..schemas import (
    AnswerCitation,
    AnswerResource,
    AnswerSection,
    AnswerStep,
    AreaInfo,
    AskRequest,
    AskResponse,
    Clarification,
)
from . import budget
from .providers import (
    AnswerProvider,
    ExtractiveProvider,
    ProviderError,
    ProviderRequest,
    SearchWordsProvider,
)
from .retrieval import Passage, retrieve
from .text import (
    asks_for_decision,
    content_tokens,
    detect_categories,
    is_case_specific,
    place_in_question,
    zip_in_question,
)
from .validation import DraftAnswer, validate

CATEGORY_OPTIONS = [
    "legal",
    "health",
    "employment",
    "language_learning",
    "housing",
    "food",
    "benefits",
    "safety",
]
STALE_AFTER = timedelta(days=180)
MAX_ATTEMPTS = 2  # the first call plus one bounded repair attempt


@dataclass
class AskContext:
    session: Session
    engine: Engine
    settings: Settings
    provider: AnswerProvider | None
    locale: str = "en"
    now: datetime | None = None


def _area_info(area: ResolvedArea | None) -> AreaInfo | None:
    if area is None:
        return None
    return AreaInfo(
        query=area.query,
        counties=list(area.counties),
        ambiguous=area.ambiguous,
        in_launch_region=area.in_launch_region,
    )


def _services(ctx: AskContext, ids: set[int]) -> dict[int, Service]:
    if not ids:
        return {}
    rows = ctx.session.execute(
        select(Service)
        .where(
            Service.id.in_(ids),
            Service.publication_state == "published",
            Service.dataset.in_(ctx.settings.visible_datasets),
        )
        .options(
            selectinload(Service.organization),
            selectinload(Service.sources).selectinload(ServiceSource.source),
        )
    ).scalars()
    return {s.id: s for s in rows}


def _resources(passages: list[Passage], services: dict[int, Service]) -> list[AnswerResource]:
    out: list[AnswerResource] = []
    for p in passages:
        s = services.get(p.service_id)
        if s and all(r.slug != s.slug for r in out):
            out.append(AnswerResource(slug=s.slug, name=s.name, organization=s.organization.name))
    return out


def _response(
    ctx: AskContext,
    outcome: str,
    area: ResolvedArea | None,
    limitations: list[str],
    passages: list[Passage] | None = None,
    clarification: Clarification | None = None,
    answer: DraftAnswer | None = None,
    provider_name: str | None = None,
) -> AskResponse:
    passages = passages or []
    services = _services(ctx, {p.service_id for p in passages})
    by_id = {p.id: p for p in passages}
    by_slug = {s.slug: s for s in services.values()}
    now = ctx.now or datetime.now(UTC)
    limits = list(limitations)

    sections: list[AnswerSection] = []
    steps: list[AnswerStep] = []
    if answer is not None:
        for draft in answer.sections:
            citations = []
            for sid in draft.source_ids:
                p = by_id[sid]
                s = services.get(p.service_id)
                if s is None:  # withdrawn between retrieval and resolution
                    continue
                first = s.sources[0].source if s.sources else None
                checked = s.human_reviewed_at or s.source_checked_at
                citations.append(
                    AnswerCitation(
                        source_id=sid,
                        service_slug=s.slug,
                        service_name=s.name,
                        organization=s.organization.name,
                        section=p.section,  # type: ignore[arg-type]
                        text_locale=p.locale,
                        source_url=first.canonical_url if first else s.url,
                        publisher=first.publisher if first else None,
                        checked_at=checked,
                        review_state=s.review_state,  # type: ignore[arg-type]
                    )
                )
                if (
                    s.review_state == "needs_recheck"
                    or checked is None
                    or now - checked > STALE_AFTER
                ):
                    limits.append("stale_source")
                if p.locale == "en":
                    limits.append("provider_text_in_english")
            if citations:
                sections.append(
                    AnswerSection(text=draft.text, quote=draft.quote, citations=citations)
                )
        for step in answer.next_steps:
            s = by_slug.get(step.resource_id)
            if s and all(existing.slug != s.slug for existing in steps):
                steps.append(
                    AnswerStep(
                        slug=s.slug,
                        name=s.name,
                        organization=s.organization.name,
                        action=step.action,
                        phone=s.phone,
                    )
                )
        limits.extend(answer.limitations)
        if outcome == "answered" and not sections:
            outcome, limits = "insufficient_evidence", [*limits, "answer_not_verified"]

    if ctx.settings.mode.value == "demo":
        limits.append("demo_data")
    if area is not None and not area.in_launch_region:
        limits.append("outside_launch_region")
    ordered = list(dict.fromkeys(limits))
    if ctx.locale == "en":
        ordered = [code for code in ordered if code != "provider_text_in_english"]
    summary = answer.summary if answer is not None and outcome == "answered" else None
    # Sections dropped while resolving (a service withdrawn meanwhile) take the summary along.
    if summary and len(sections) < len(answer.sections if answer else []):
        summary = None
    return AskResponse(
        outcome=outcome,  # type: ignore[arg-type]
        summary=summary,
        sections=sections,
        next_steps=steps,
        resources=_resources(passages, services),
        limitations=ordered,
        clarification=clarification,
        area=_area_info(area),
        provider=provider_name or (ctx.provider.name if ctx.provider else "none"),
    )


def without_model_words(answer: DraftAnswer) -> DraftAnswer:
    """The answer without the model's own words: no summary, each listing shown by its quote.

    Used when the question asks whether the person qualifies. There the model's words could
    read as a decision, which D-023 rules out, so only the providers' quotes are shown, under
    the note that OpenAid can't decide (D-061).
    """
    return answer.model_copy(
        update={
            "summary": None,
            "sections": [s.model_copy(update={"text": s.quote}) for s in answer.sections],
        }
    )


SEARCH_WORDS_MAX = 6
# Search-word calls the provider failed in this process, so an evaluation can tell "no listing
# matched" from "the model was never asked" (D-059 counts refused reservations the same way).
search_word_failures = 0
SEARCH_CHARS_MAX = 80


def parse_search_words(raw: str) -> str | None:
    """The model's suggested search words, reduced to plain words; None if unusable."""
    try:
        value = json.loads(raw).get("search")
    except (ValueError, AttributeError):
        return None
    if not isinstance(value, str):
        return None
    value = re.sub(r"<[^>]*>", " ", value)
    words = re.sub(r"[^\w\s'-]|\d|_", " ", value).split()[:SEARCH_WORDS_MAX]
    text = " ".join(words)[:SEARCH_CHARS_MAX].strip()
    return text or None


def _search_words(ctx: AskContext, question: str) -> str | None:
    provider = ctx.provider
    if not isinstance(provider, SearchWordsProvider):
        return None
    estimate = provider.estimate_search_tokens(question)
    if provider.billable and not budget.reserve(
        ctx.engine,
        provider.name,
        estimate,
        ctx.settings.assistant_daily_call_limit,
        ctx.settings.assistant_daily_token_limit,
    ):
        return None
    try:
        raw, used = provider.search_words(question)
    except ProviderError:
        global search_word_failures
        search_word_failures += 1
        if provider.billable:
            budget.settle(ctx.engine, provider.name, estimate, estimate)
        return None
    if provider.billable:
        budget.settle(ctx.engine, provider.name, estimate, used)
    return parse_search_words(raw)


def ask(ctx: AskContext, req: AskRequest) -> AskResponse:
    limitations: list[str] = []
    if is_case_specific(req.question) or asks_for_decision(req.question):
        limitations.append("no_eligibility_determination")

    area: ResolvedArea | None = None
    place = req.area or place_in_question(req.question)
    if not place and zip_in_question(req.question):
        # ZIP lookup is not supported yet; ask for a county rather than ignore the location.
        which = Clarification(code="which_area", options=list(LAUNCH_COUNTIES))
        return _response(ctx, "needs_clarification", None, limitations, clarification=which)
    if place:
        try:
            area = resolve_area(place)
        except (UnknownArea, ZipNotSupported):
            which = Clarification(code="which_area", options=list(LAUNCH_COUNTIES))
            return _response(ctx, "needs_clarification", None, limitations, clarification=which)

    tokens = content_tokens(req.question)
    which_need = Clarification(code="which_need", options=CATEGORY_OPTIONS)
    if not tokens:
        return _response(ctx, "needs_clarification", area, limitations, clarification=which_need)

    passages = retrieve(ctx.session, req.question, ctx.settings.visible_datasets, area, req.locale)
    if not passages:
        # No listing shares the question's words: let the model name the service (D-045).
        words = _search_words(ctx, req.question)
        if words:
            passages = retrieve(ctx.session, words, ctx.settings.visible_datasets, area, req.locale)
        if not passages:
            return _response(
                ctx, "insufficient_evidence", area, [*limitations, "no_matching_services"]
            )
        limitations.append("search_reworded")

    if not detect_categories(req.question) and len(tokens) <= 2:
        services = _services(ctx, {p.service_id for p in passages})
        spanned = {c for s in services.values() for c in s.categories}
        if len(spanned) >= 3:
            return _response(
                ctx, "needs_clarification", area, limitations, passages, clarification=which_need
            )

    provider = ctx.provider
    if provider is None:
        return _response(
            ctx, "temporarily_unavailable", area, [*limitations, "provider_unavailable"], passages
        )

    def unavailable(code: str) -> AskResponse:
        # D-047: when the outside service can't answer, quote the listings instead, through the
        # same validator, rather than show no answer at all.
        if not provider.billable:
            return _response(ctx, "temporarily_unavailable", area, [*limitations, code], passages)
        local = ExtractiveProvider()
        raw, _ = local.generate(ProviderRequest(req.question, req.locale, passages, []))
        answer, _errors = validate(raw, passages)
        if answer is None or answer.outcome != "answered":
            return _response(ctx, "temporarily_unavailable", area, [*limitations, code], passages)
        return _response(
            ctx,
            "answered",
            area,
            [*limitations, "quotes_only"],
            passages,
            answer=answer,
            provider_name=local.name,
        )

    errors: list[str] = []
    for _attempt in range(MAX_ATTEMPTS):
        request = ProviderRequest(req.question, req.locale, passages, errors)
        estimate = provider.estimate_tokens(request)
        if provider.billable and not budget.reserve(
            ctx.engine,
            provider.name,
            estimate,
            ctx.settings.assistant_daily_call_limit,
            ctx.settings.assistant_daily_token_limit,
        ):
            return unavailable("budget_exhausted")
        try:
            raw, used = provider.generate(request)
        except ProviderError as exc:
            if provider.billable:
                budget.settle(ctx.engine, provider.name, estimate, estimate)
            return unavailable(exc.code)
        if provider.billable:
            budget.settle(ctx.engine, provider.name, estimate, used)
        answer, errors = validate(raw, passages)
        if answer is not None:
            if asks_for_decision(req.question) or (
                "no_eligibility_determination" in answer.limitations
            ):
                answer = without_model_words(answer)
            return _response(ctx, answer.outcome, area, limitations, passages, answer=answer)
    return _response(
        ctx, "insufficient_evidence", area, [*limitations, "answer_not_verified"], passages
    )

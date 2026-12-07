"""Deterministic, explainable matching.

Order of operations (docs/DECISIONS.md D-005):
1. Visibility: published, in a visible dataset.
2. Hard constraints: category, coverage of EVERY county the area resolves to,
   provider language, delivery mode, fee. A service whose attribute is unknown
   fails a hard constraint unless include_unknown is set, and then it is
   labelled with an *_unknown reason.
3. Ranking of what remains: text relevance, county-specific coverage over
   statewide/national, language/mode match, freshness. Tie-breaker: name, id.
"""

import difflib
import math
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlalchemy import (
    ColumnElement,
    Float,
    String,
    and_,
    case,
    cast,
    exists,
    func,
    literal,
    not_,
    or_,
    select,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Session, selectinload

from .assistant.text import content_tokens
from .geo import ResolvedArea
from .lexicon import SPELLING_WORDS, alternatives, concept_for, is_arabic, is_filler
from .models import Service, ServiceArea, ServiceLanguage, ServiceLocation
from .schemas import Reason, SearchRequest

FRESH_WINDOW = timedelta(days=180)


@dataclass
class SearchPlan:
    req: SearchRequest
    area: ResolvedArea | None
    datasets: list[str]
    now: datetime = field(default_factory=lambda: datetime.now(UTC))
    # Last resort when nothing matches every word (D-035): match at least half of them.
    partial: bool = False
    # Filled by search(): miles from the searched place to each result's nearest office (D-038).
    distances: dict[int, float] = field(default_factory=dict)


_CONFIGS = ("english", "spanish", "simple")


def translated_query(q: str) -> tuple[str, str] | None:
    """A tsquery built from the cross-language vocabulary, or None when it adds nothing.

    Returns (all words required, any word) expressions. Every content word stays required:
    a word the vocabulary knows may match any of its record words, a word it does not know
    must match as typed. That includes Arabic words the vocabulary does not know: no record
    is written in Arabic, so such a query finds nothing instead of dropping the word (D-028).
    Only a few Arabic filler words ("language", "service") are dropped.
    """
    groups = word_groups(q)
    if not groups:
        return None
    # Tokens and vocabulary terms are letters only, so these are safe tsquery expressions.
    required = " & ".join("(" + " | ".join(g) + ")" for g in groups)
    every = groups + word_groups(q, soft=True)
    anyword = " | ".join(dict.fromkeys(w for g in every for w in g))
    return required, anyword


# Preferences rather than topics: they rank results but never exclude them ("cheap clinic"
# should list clinics; the fee filter is the hard version of "cheap").
SOFT_CONCEPTS = frozenset({"affordable", "evening"})


def word_groups(q: str, *, soft: bool = False) -> list[list[str]]:
    """One group per content word: the word, plus its record words when the vocabulary knows it.

    Stopwords such as "help", "find" and "near" are already left out by content_tokens, so
    "help finding a job" needs only "job" (D-035). With soft=True, returns only the preference
    words, which callers use for ranking.
    """
    groups = []
    for token in content_tokens(q):
        concept = concept_for(token)
        is_soft = concept is not None and concept.key in SOFT_CONCEPTS
        if is_soft != soft:
            continue
        if concept:
            groups.append(alternatives(token))
        elif not is_filler(token):
            groups.append([token])
    return groups


def _group_matches(group: list[str]) -> ColumnElement:
    expr = " | ".join(group)
    return or_(*[Service.search_vector.op("@@")(func.to_tsquery(cfg, expr)) for cfg in _CONFIGS])


def _matched_groups(q: str) -> ColumnElement:
    """How many of the query's word groups a record matches."""
    return sum(
        (case((_group_matches(g), 1), else_=0) for g in word_groups(q)),
        literal(0),
    )


PARTIAL_BELOW = 3


def partial_possible(q: str | None) -> bool:
    """Only for three or more content words. With two, half would be one word, and "divorce
    lawyer" would list immigration lawyers; an empty result is safer there (D-028)."""
    return bool(q) and len(word_groups(q or "")) >= 3


def _tsquery(q: str, partial: bool = False) -> ColumnElement:
    if partial:
        # At least half the content words, and always more than none.
        needed = max(1, math.ceil(len(word_groups(q)) / 2))
        return _matched_groups(q) >= needed
    matches = [
        Service.search_vector.op("@@")(func.websearch_to_tsquery(cfg, q)) for cfg in _CONFIGS
    ]
    translated = translated_query(q)
    if translated:
        matches += [
            Service.search_vector.op("@@")(func.to_tsquery(cfg, translated[0])) for cfg in _CONFIGS
        ]
    return or_(*matches)


def _covers(county: str) -> ColumnElement:
    return exists().where(
        ServiceArea.service_id == Service.id,
        ServiceArea.code.in_([county, county.split("-")[0], "US"]),
    )


_has_any_area = exists().where(ServiceArea.service_id == Service.id)
_has_any_language = exists().where(ServiceLanguage.service_id == Service.id)


def _conditions(plan: SearchPlan, skip: str | None = None) -> list[ColumnElement]:
    req = plan.req
    include_unknown = req.include_unknown or skip == "include_unknown"
    conds: list[ColumnElement] = [
        Service.publication_state == "published",
        Service.dataset.in_(plan.datasets),
    ]
    if req.q and skip != "q":
        conds.append(_tsquery(req.q, plan.partial))
    if req.categories and skip != "categories":
        conds.append(Service.categories.op("&&")(cast(req.categories, ARRAY(String))))
    if plan.area and skip != "area":
        covered = and_(*[_covers(c) for c in plan.area.counties])
        conds.append(or_(covered, not_(_has_any_area)) if include_unknown else covered)
    if req.languages and skip != "languages":
        listed = exists().where(
            ServiceLanguage.service_id == Service.id, ServiceLanguage.language.in_(req.languages)
        )
        conds.append(or_(listed, not_(_has_any_language)) if include_unknown else listed)
    if req.modes and skip != "modes":
        offered = Service.delivery_modes.op("&&")(cast(req.modes, ARRAY(String)))
        unknown = func.cardinality(Service.delivery_modes) == 0
        conds.append(or_(offered, unknown) if include_unknown else offered)
    if req.fees and skip != "fees":
        matches = Service.fee_status.in_(req.fees)
        conds.append(or_(matches, Service.fee_status == "unknown") if include_unknown else matches)
    return conds


def _score(plan: SearchPlan) -> ColumnElement:
    req = plan.req
    score: ColumnElement = literal(0.0, Float)
    if req.q:
        tsq = func.websearch_to_tsquery("simple", req.q)
        score = (
            score
            + func.ts_rank(Service.search_vector, tsq) * 4
            + func.ts_rank(Service.search_vector, func.websearch_to_tsquery("english", req.q)) * 4
        )
        translated = translated_query(req.q)
        if translated:
            for cfg in ("simple", "english"):
                tsq = func.to_tsquery(cfg, translated[1])
                score = score + func.ts_rank(Service.search_vector, tsq) * 2
        if plan.partial:
            # Records matching more of the words come first.
            score = score + _matched_groups(req.q) * 10
    if plan.area:
        local = exists().where(
            ServiceArea.service_id == Service.id,
            ServiceArea.code.in_(list(plan.area.counties)),
        )
        state = exists().where(ServiceArea.service_id == Service.id, ServiceArea.code == "IL")
        score = score + case((local, 1.0), (state, 0.25), else_=0.0)
    if req.languages:
        score = score + case(
            (
                exists().where(
                    ServiceLanguage.service_id == Service.id,
                    ServiceLanguage.language.in_(req.languages),
                ),
                1.0,
            ),
            else_=0.0,
        )
    if req.modes:
        score = score + case(
            (Service.delivery_modes.op("&&")(cast(req.modes, ARRAY(String))), 0.5), else_=0.0
        )
    checked = func.coalesce(Service.human_reviewed_at, Service.source_checked_at)
    score = score + case((checked >= plan.now - FRESH_WINDOW, 0.3), else_=0.0)
    return score


def count(session: Session, plan: SearchPlan, skip: str | None = None) -> int:
    stmt = select(func.count()).select_from(Service).where(*_conditions(plan, skip))
    return session.execute(stmt).scalar_one()


EARTH_MILES = 3958.8


def _miles(lat: float, lon: float) -> ColumnElement:
    """Great-circle miles from (lat, lon) to each office, in SQL (haversine)."""
    dlat = func.radians(ServiceLocation.latitude - lat)
    dlon = func.radians(ServiceLocation.longitude - lon)
    a = func.power(func.sin(dlat / 2), 2) + func.cos(func.radians(lat)) * func.cos(
        func.radians(ServiceLocation.latitude)
    ) * func.power(func.sin(dlon / 2), 2)
    return 2 * EARTH_MILES * func.asin(func.sqrt(a))


def nearest_office(plan: SearchPlan) -> ColumnElement | None:
    """Miles to the closest geocoded office of each service, or None without a starting point."""
    if not plan.area or not plan.area.point:
        return None
    lat, lon = plan.area.point
    return (
        select(func.min(_miles(lat, lon)))
        .where(ServiceLocation.service_id == Service.id, ServiceLocation.latitude.is_not(None))
        .correlate(Service)
        .scalar_subquery()
    )


def search(session: Session, plan: SearchPlan) -> tuple[int, list[Service]]:
    req = plan.req
    total = count(session, plan)
    score = _score(plan).label("score")
    distance = nearest_office(plan)
    dist_col = (distance if distance is not None else cast(literal(None), Float)).label("distance")
    if req.sort == "nearest" and distance is not None:
        order = [dist_col.asc().nulls_last(), score.desc(), Service.name.asc(), Service.id.asc()]
    else:
        order = [score.desc(), Service.name.asc(), Service.id.asc()]
    stmt = (
        select(Service, score, dist_col)
        .where(*_conditions(plan))
        .options(
            selectinload(Service.organization),
            selectinload(Service.areas),
            selectinload(Service.languages),
            selectinload(Service.locations),
        )
        .order_by(*order)
        .offset((req.page - 1) * req.page_size)
        .limit(req.page_size)
    )
    rows = session.execute(stmt).all()
    plan.distances = {row[0].id: round(float(row[2]), 1) for row in rows if row[2] is not None}
    return total, [row[0] for row in rows]


_VOCAB_TTL_SECONDS = 300
_vocab_cache: dict[tuple[str, ...], tuple[float, frozenset[str]]] = {}


def _vocabulary(session: Session, datasets: list[str]) -> frozenset[str]:
    """Folded words of every visible published record, plus the cross-language vocabulary.

    Cached for a few minutes: a stale list can only make a spelling suggestion miss, and a
    suggestion is only shown when the corrected search returns results.
    """
    key = tuple(sorted(datasets))
    cached = _vocab_cache.get(key)
    if cached and time.monotonic() - cached[0] < _VOCAB_TTL_SECONDS:
        return cached[1]
    texts = session.execute(
        select(Service.search_text, Service.description_es).where(
            Service.publication_state == "published", Service.dataset.in_(datasets)
        )
    ).all()
    words = set(SPELLING_WORDS)
    for search_text, description_es in texts:
        words.update(content_tokens(f"{search_text or ''} {description_es or ''}", limit=None))
    vocab = frozenset(w for w in words if len(w) >= 3 and not w.isdigit())
    _vocab_cache[key] = (time.monotonic(), vocab)
    return vocab


def corrected_query(session: Session, plan: SearchPlan) -> str | None:
    """The query with misspelled words replaced by the closest word records use, or None.

    Only words of 4 or more letters that neither a record nor the vocabulary contains are
    changed, and only to a word at least 80% similar. Arabic words are left alone.
    """
    if not plan.req.q:
        return None
    vocab = _vocabulary(session, plan.datasets)
    changed = False
    out = []
    for token in content_tokens(plan.req.q):
        if len(token) < 4 or is_arabic(token) or token in vocab or concept_for(token):
            out.append(token)
            continue
        match = difflib.get_close_matches(token, vocab, n=1, cutoff=0.8)
        if match:
            out.append(match[0])
            changed = True
        else:
            out.append(token)
    return " ".join(out) if changed else None


def relaxations(session: Session, plan: SearchPlan) -> list[tuple[str, int]]:
    """For an empty result, how many results removing each single filter would give."""
    req = plan.req
    active = [
        name
        for name, on in (
            ("categories", bool(req.categories)),
            ("area", plan.area is not None),
            ("languages", bool(req.languages)),
            ("modes", bool(req.modes)),
            ("fees", bool(req.fees)),
            ("q", bool(req.q)),
            ("include_unknown", not req.include_unknown),
        )
        if on
    ]
    out = []
    for name in active:
        n = count(session, plan, skip=name)
        if n > 0:
            out.append((name, n))
    return out


def reasons_for(service: Service, plan: SearchPlan) -> list[Reason]:
    """Reasons grounded in stored fields. Mirrors the SQL constraints above."""
    req = plan.req
    reasons: list[Reason] = []
    codes = {a.code for a in service.areas}
    if plan.area:
        if not codes:
            reasons.append(Reason(code="coverage_unknown"))
        else:
            local = [c for c in plan.area.counties if c in codes]
            for c in local:
                reasons.append(Reason(code="serves_county", value=c))
            if not local:
                if "IL" in codes:
                    reasons.append(Reason(code="serves_state", value="IL"))
                elif "US" in codes:
                    reasons.append(Reason(code="serves_nation", value="US"))
    if req.languages:
        langs = {entry.language for entry in service.languages}
        if not langs:
            reasons.append(Reason(code="language_unknown"))
        for lang in req.languages:
            if lang in langs:
                reasons.append(Reason(code="language_listed", value=lang))
    if req.modes:
        if not service.delivery_modes:
            reasons.append(Reason(code="mode_unknown"))
        for mode in req.modes:
            if mode in service.delivery_modes:
                reasons.append(Reason(code="mode_available", value=mode))
    if req.fees:
        if service.fee_status == "unknown":
            reasons.append(Reason(code="fee_unknown"))
        elif service.fee_status in req.fees:
            reasons.append(Reason(code="fee_matches", value=service.fee_status))
    for cat in req.categories:
        if cat in service.categories:
            reasons.append(Reason(code="category", value=cat))
    return reasons

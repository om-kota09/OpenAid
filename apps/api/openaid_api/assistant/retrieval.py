"""Lexical retrieval over service chunks (the measured baseline).

Visibility and geography are applied in SQL before ranking and re-checked on the rows that
come back. Ranking is full-text relevance across English, Spanish and French stemming on
accent-folded text, with a boost for categories named in the question.

Dense multilingual embeddings are not implemented yet: this environment cannot download an
embedding model and pgvector is not installed (docs/DECISIONS.md D-023). `fuse` implements
reciprocal-rank fusion so a dense ranking can be added without changing callers.
"""

import math
from dataclasses import dataclass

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
    null,
    or_,
    select,
)
from sqlalchemy.dialects.postgresql import ARRAY, array
from sqlalchemy.orm import Session

from ..geo import ResolvedArea
from ..lexicon import alternatives, concept_for, is_arabic
from ..models import Service, ServiceArea, ServiceChunk
from .text import content_tokens, detect_categories

MAX_SERVICES = 5
CHUNKS_PER_SERVICE = 2


@dataclass(frozen=True)
class Passage:
    id: str  # opaque source ID given to the provider: "c<chunk id>"
    chunk_id: int
    service_id: int
    service_slug: str
    service_name: str
    section: str
    locale: str
    text: str
    score: float


def fuse(rankings: list[list[int]], k: int = 60) -> list[int]:
    """Reciprocal-rank fusion of several rankings of the same IDs (higher is better)."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank + 1)
    return sorted(scores, key=lambda item: (-scores[item], item))


def _covers_all(counties: tuple[str, ...]):
    return and_(
        *[
            exists().where(
                ServiceArea.service_id == Service.id,
                ServiceArea.code.in_([c, c.split("-")[0], "US"]),
            )
            for c in counties
        ]
    )


def retrieve(
    session: Session,
    question: str,
    datasets: list[str],
    area: ResolvedArea | None,
    locale: str | None = None,
) -> list[Passage]:
    # Each question word is one slot for the coverage rule below. A word the cross-language
    # vocabulary knows fills its slot with any of its record words ("avocat" -> lawyer,
    # attorney, abogado, legal); an Arabic word it does not know cannot match any record.
    typed_words = [
        t for t in content_tokens(question, drop_place=True) if concept_for(t) or not is_arabic(t)
    ]
    if not typed_words:
        return []
    tokens = [" | ".join(alternatives(t, folded=True)) for t in typed_words]
    # Tokens and vocabulary terms are letters and digits only, so this is a safe tsquery.
    expr = " | ".join(tokens)
    queries = [func.to_tsquery(cfg, expr) for cfg in ("english", "spanish", "simple")]
    matches = or_(*[ServiceChunk.search_vector.op("@@")(q) for q in queries])
    # The words as typed rank again on top, so text in the asker's own language comes first
    # when a record has it.
    typed = [
        func.to_tsquery(cfg, " | ".join(typed_words)) for cfg in ("english", "spanish", "simple")
    ]
    rank: ColumnElement[float] = sum(
        (func.ts_rank_cd(ServiceChunk.search_vector, q) for q in [*queries, *typed]),
        literal(0.0, Float),
    )
    categories = detect_categories(question)
    if categories:
        boost = case((Service.categories.op("&&")(cast(categories, ARRAY(String))), 1.5), else_=1.0)
        rank = rank * boost

    conditions = [
        matches,
        ServiceChunk.service_version == Service.version,
        Service.publication_state == "published",
        Service.dataset.in_(datasets),
    ]
    if area:
        conditions.append(_covers_all(area.counties))

    # Which question words each chunk matches, so a service must match enough of the
    # question (across its chunks) to count as relevant. One shared word such as "source"
    # is not evidence.
    matched_words = func.array_remove(
        array(
            [
                case(
                    (
                        or_(
                            *[
                                ServiceChunk.search_vector.op("@@")(func.to_tsquery(cfg, token))
                                for cfg in ("english", "spanish", "simple")
                            ]
                        ),
                        literal(i),
                    ),
                    else_=null(),
                )
                for i, token in enumerate(tokens)
            ]
        ),
        null(),
    )
    rows = session.execute(
        select(
            ServiceChunk, Service.slug, Service.name, Service.publication_state, rank, matched_words
        )
        .join(Service, Service.id == ServiceChunk.service_id)
        .where(*conditions)
        .order_by(rank.desc(), ServiceChunk.id)
        .limit(80)
    ).all()

    needed = math.ceil(len(tokens) / 2)
    per_service: dict[int, list[Passage]] = {}
    coverage: dict[int, set[int]] = {}
    best: dict[int, float] = {}
    for chunk, slug, name, state, score, words in rows:
        # Re-check visibility on the returned rows (defence in depth).
        if state != "published":
            continue
        coverage.setdefault(chunk.service_id, set()).update(words or [])
        best.setdefault(chunk.service_id, float(score))
        bucket = per_service.setdefault(chunk.service_id, [])
        bucket.append(
            Passage(
                id=f"c{chunk.id}",
                chunk_id=chunk.id,
                service_id=chunk.service_id,
                service_slug=slug,
                service_name=name,
                section=chunk.section,
                locale=chunk.locale,
                text=chunk.text,
                score=float(score),
            )
        )
    # Provider text in the asker's language comes first when a record has it; translated
    # vocabulary matches English text more often, which is not a reason to skip it.
    for sid, bucket in per_service.items():
        bucket.sort(key=lambda p: (p.locale != locale, -p.score, p.chunk_id))
        per_service[sid] = bucket[:CHUNKS_PER_SERVICE]
    # A service in a category the question names covers the "what kind of help" part of the
    # question even when its wording differs ("insurance" vs "coverage").
    if categories:
        in_category = set(
            session.execute(
                select(Service.id).where(
                    Service.id.in_(list(per_service)),
                    Service.categories.op("&&")(cast(categories, ARRAY(String))),
                )
            ).scalars()
        )
        for sid in in_category:
            coverage[sid].add(-1)
    # Words that describe help without naming a kind of it ("free", "bill", "evening") are
    # not evidence on their own: every fee line says "Cost ...", so "electricity bill" matched
    # every listing through "bill". When the question also names something, a service must
    # match at least one of those words or the category the question names (D-058).
    modifiers = {
        i for i, word in enumerate(typed_words) if (c := concept_for(word)) and c.category is None
    }
    names_something = len(modifiers) < len(typed_words)
    relevant = [
        sid
        for sid in per_service
        if len(coverage[sid]) >= needed and (not names_something or coverage[sid] - modifiers)
    ]
    # Words that name a kind of help ("immigration", "lawyer", "eviction") come first: a
    # service whose own text mentions more of them outranks one that only shares their broad
    # category, and among those, one in the category the question names comes first.
    # Otherwise "free help with an immigration case" put eviction services, which match
    # "free", "case" and the legal category, above immigration legal services.
    topic = {i for i, word in enumerate(typed_words) if detect_categories(word)}
    relevant.sort(
        key=lambda sid: (
            -len(coverage[sid] & topic),
            -1 not in coverage[sid],
            -len(coverage[sid]),
            -best[sid],
            sid,
        )
    )
    return [p for sid in relevant[:MAX_SERVICES] for p in per_service[sid]]

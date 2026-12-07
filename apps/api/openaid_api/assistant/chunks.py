"""Build retrieval chunks from published service fields.

One chunk per meaningful section, so a citation points at the part of the record that
supports a claim. Sections built from structured fields (fees, languages, coverage) are
short factual sentences; free-text sections keep the provider's own wording.
"""

from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from ..geo import COUNTY_NAMES
from ..models import Service, ServiceChunk
from .text import fold

FEE_TEXT = {
    "free": "Free",
    "sliding_scale": "Cost based on income",
    "fees_vary": "Fees vary",
    "paid": "Fee required",
}
LANGUAGE_NAMES = {
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "ar": "Arabic",
    "pl": "Polish",
    "zh": "Chinese",
    "ko": "Korean",
    "tl": "Tagalog",
    "hi": "Hindi",
    "ur": "Urdu",
    "uk": "Ukrainian",
    "ru": "Russian",
    "vi": "Vietnamese",
    "pt": "Portuguese",
}
# Search-only keywords per category (English and Spanish). Never shown or quoted.
CATEGORY_KEYWORDS = {
    "legal": "legal help lawyer ayuda legal abogado",
    "health": "health care clinic salud clinica",
    "employment": "jobs employment work empleo trabajo",
    "language_learning": "english classes esl clases de ingles",
    "housing": "housing rent eviction vivienda renta desalojo",
    "food": "food pantry groceries comida despensa alimentos",
    "benefits": "public benefits snap cash assistance beneficios ayuda",
    "safety": "domestic violence safety violencia domestica seguridad",
}


@dataclass(frozen=True)
class ChunkDraft:
    section: str
    locale: str
    text: str
    keywords: str = ""


def _area_text(code: str) -> str:
    if code == "US":
        return "nationwide"
    if code == "IL":
        return "all of Illinois"
    return COUNTY_NAMES.get(code, code)


def build_chunks(s: Service) -> list[ChunkDraft]:
    drafts = [
        ChunkDraft(
            "overview",
            "en",
            f"{s.name}. {s.description.strip()}",
            " ".join([s.synonyms or ""] + [CATEGORY_KEYWORDS.get(c, "") for c in s.categories]),
        )
    ]
    if s.description_es:
        drafts.append(ChunkDraft("overview", "es", s.description_es.strip(), s.synonyms or ""))
    if s.eligibility:
        drafts.append(ChunkDraft("eligibility", "en", s.eligibility.strip()))
    if s.fee_status in FEE_TEXT:
        detail = f" {s.fee_details.strip()}" if s.fee_details else ""
        drafts.append(
            ChunkDraft(
                "fees", "en", f"Cost listed by the provider: {FEE_TEXT[s.fee_status]}.{detail}"
            )
        )
    if s.what_to_bring:
        items = "; ".join(item.strip() for item in s.what_to_bring)
        drafts.append(ChunkDraft("what_to_bring", "en", f"What to bring, as listed: {items}."))
    languages = sorted(entry.language for entry in s.languages)
    if languages:
        names = ", ".join(LANGUAGE_NAMES.get(code, code) for code in languages)
        drafts.append(ChunkDraft("languages", "en", f"Languages listed by the provider: {names}."))
    areas = sorted(a.code for a in s.areas)
    if areas:
        names = ", ".join(_area_text(code) for code in areas)
        drafts.append(
            ChunkDraft("coverage", "en", f"Service area listed by the provider: {names}.")
        )
    return drafts


def reindex(session: Session, service_ids: list[int] | None = None) -> int:
    """Rebuild chunks for services whose chunks are missing or older than the live version.

    Runs inside the caller's transaction so chunks commit together with the change.
    """
    query = select(Service).options(selectinload(Service.languages), selectinload(Service.areas))
    if service_ids is not None:
        query = query.where(Service.id.in_(service_ids))
    rebuilt = 0
    for s in session.execute(query).scalars():
        current = session.execute(
            select(ServiceChunk.service_version).where(ServiceChunk.service_id == s.id).limit(1)
        ).scalar_one_or_none()
        if current == s.version:
            continue
        session.execute(delete(ServiceChunk).where(ServiceChunk.service_id == s.id))
        for d in build_chunks(s):
            session.add(
                ServiceChunk(
                    service_id=s.id,
                    service_version=s.version,
                    section=d.section,
                    locale=d.locale,
                    text=d.text,
                    search_text=fold(f"{d.text} {d.keywords}".strip()),
                )
            )
        rebuilt += 1
    session.flush()
    return rebuilt

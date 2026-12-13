"""Editor endpoints: review queue, edits with optimistic concurrency, review, publication.

Every write is a single transaction: a conditional UPDATE on (id, version) so two
editors cannot silently overwrite each other (409 conflict instead), plus an
immutable revision snapshot, a review event and an audit event.
"""

import json
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session, selectinload

from .assistant.chunks import reindex
from .auth import Principal, require_editor
from .db import get_session
from .importer import AREA_PATTERN
from .models import (
    AdminAuditEvent,
    CorrectionReport,
    ResourceRevision,
    ReviewEvent,
    Service,
    ServiceArea,
    ServiceLanguage,
)
from .schemas import Category, DeliveryMode, FeeStatus, LanguageCode


class Conflict(Exception):
    def __init__(self, current_version: int):
        self.current_version = current_version


class NotFound(Exception):
    pass


router = APIRouter(prefix="/v1/admin", tags=["admin"])

EDITABLE_FIELDS = (
    "name description description_es categories delivery_modes fee_status fee_details "
    "eligibility what_to_bring phone email url synonyms"
).split()


class ServiceChanges(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=3, max_length=300)
    description: str | None = Field(default=None, min_length=10)
    description_es: str | None = None
    categories: list[Category] | None = Field(default=None, min_length=1)
    delivery_modes: list[DeliveryMode] | None = None
    fee_status: FeeStatus | None = None
    fee_details: str | None = None
    eligibility: str | None = None
    what_to_bring: list[str] | None = None
    phone: str | None = None
    email: str | None = None
    url: str | None = Field(default=None, pattern=r"^https://")
    synonyms: str | None = None
    areas: list[Annotated[str, Field(pattern=AREA_PATTERN)]] | None = Field(
        default=None, max_length=50
    )
    languages: list[LanguageCode] | None = Field(default=None, max_length=30)

    # None means "not changed" for these; an explicit null would empty a column every listing
    # needs (and used to fail as a 500), so it is refused like any other invalid value.
    @model_validator(mode="after")
    def _required_fields_stay_set(self) -> "ServiceChanges":
        cleared = sorted(
            f for f in self.model_fields_set & REQUIRED_FIELDS if getattr(self, f) is None
        )
        if cleared:
            raise ValueError(f"cannot be cleared: {', '.join(cleared)}")
        return self


REQUIRED_FIELDS = frozenset(
    {"name", "description", "categories", "delivery_modes", "fee_status", "areas", "languages"}
)


class EditRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int
    changes: ServiceChanges
    note: str | None = Field(default=None, max_length=1000)


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int
    note: str | None = Field(default=None, max_length=1000)


class PublicationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int
    state: Literal["draft", "published", "archived"]
    note: str | None = Field(default=None, max_length=1000)


class AdminService(BaseModel):
    id: int
    slug: str
    name: str
    organization: str
    publication_state: str
    review_state: str
    dataset: str
    version: int
    open_corrections: int
    updated_at: datetime


class AdminServiceDetail(AdminService):
    fields: dict[str, Any]
    areas: list[str]
    languages: list[str]
    revisions: list[dict[str, Any]]


class CorrectionItem(BaseModel):
    id: int
    service_id: int
    service_slug: str
    field: str
    message: str
    status: str
    created_at: datetime


class CorrectionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["resolved", "dismissed"]


class Me(BaseModel):
    subject: str
    role: str


def _snapshot(s: Service) -> str:
    data: dict[str, Any] = {f: getattr(s, f) for f in EDITABLE_FIELDS}
    data["areas"] = sorted(a.code for a in s.areas)
    data["languages"] = sorted(lang.language for lang in s.languages)
    data["publication_state"] = s.publication_state
    data["review_state"] = s.review_state
    return json.dumps(data, sort_keys=True, ensure_ascii=False, default=str)


def _bump(session: Session, service_id: int, expected: int, values: dict[str, Any]) -> Service:
    """Atomic compare-and-set on version. Raises Conflict or NotFound."""
    result = session.execute(
        update(Service)
        .where(Service.id == service_id, Service.version == expected)
        .values(version=Service.version + 1, updated_at=func.now(), **values)
        .returning(Service.id)
    ).first()
    if result is None:
        current = session.execute(
            select(Service.version).where(Service.id == service_id)
        ).scalar_one_or_none()
        session.rollback()
        if current is None:
            raise NotFound()
        raise Conflict(current)
    session.expire_all()
    return session.execute(
        select(Service)
        .where(Service.id == service_id)
        .options(
            selectinload(Service.areas),
            selectinload(Service.languages),
            selectinload(Service.organization),
        )
    ).scalar_one()


def _record(
    session: Session,
    s: Service,
    who: Principal,
    action: str,
    kind: str,
    note: str | None,
    detail: dict,
) -> None:
    session.add(
        ResourceRevision(
            service_id=s.id,
            version=s.version,
            snapshot=_snapshot(s),
            origin="editor",
            actor=who.subject,
        )
    )
    session.add(
        ReviewEvent(service_id=s.id, kind=kind, actor=who.subject, actor_type="human", note=note)
    )
    session.add(
        AdminAuditEvent(
            actor=who.subject,
            action=action,
            target_type="service",
            target_id=str(s.id),
            detail=json.dumps(detail, sort_keys=True, default=str),
        )
    )
    reindex(session, [s.id])
    session.commit()


def _summary(s: Service, open_corrections: int) -> AdminService:
    return AdminService(
        id=s.id,
        slug=s.slug,
        name=s.name,
        organization=s.organization.name,
        publication_state=s.publication_state,
        review_state=s.review_state,
        dataset=s.dataset,
        version=s.version,
        open_corrections=open_corrections,
        updated_at=s.updated_at,
    )


def _open_counts(session: Session) -> dict[int, int]:
    rows = session.execute(
        select(CorrectionReport.service_id, func.count())
        .where(CorrectionReport.status == "open")
        .group_by(CorrectionReport.service_id)
    ).all()
    return {sid: n for sid, n in rows}


@router.get("/me", response_model=Me)
def me(who: Principal = Depends(require_editor)) -> Me:
    return Me(subject=who.subject, role=who.role)


@router.get("/services", response_model=list[AdminService])
def queue(
    review_state: str | None = None,
    session: Session = Depends(get_session),
    who: Principal = Depends(require_editor),
) -> list[AdminService]:
    stmt = select(Service).options(selectinload(Service.organization))
    if review_state:
        stmt = stmt.where(Service.review_state == review_state)
    # Records needing attention first: open corrections, then needs_recheck/unreviewed, then oldest.
    services = (
        session.execute(stmt.order_by(Service.updated_at.asc(), Service.id.asc())).scalars().all()
    )
    counts = _open_counts(session)
    priority = {"needs_recheck": 0, "unreviewed": 1, "source_checked": 2, "human_reviewed": 3}
    services = sorted(
        services, key=lambda s: (-counts.get(s.id, 0), priority.get(s.review_state, 9))
    )
    return [_summary(s, counts.get(s.id, 0)) for s in services]


@router.get("/services/{service_id}", response_model=AdminServiceDetail)
def service_detail(
    service_id: int,
    session: Session = Depends(get_session),
    who: Principal = Depends(require_editor),
) -> AdminServiceDetail:
    s = session.execute(
        select(Service)
        .where(Service.id == service_id)
        .options(
            selectinload(Service.areas),
            selectinload(Service.languages),
            selectinload(Service.organization),
        )
    ).scalar_one_or_none()
    if s is None:
        raise NotFound()
    revisions = (
        session.execute(
            select(ResourceRevision)
            .where(ResourceRevision.service_id == s.id)
            .order_by(ResourceRevision.version.desc())
            .limit(20)
        )
        .scalars()
        .all()
    )
    return AdminServiceDetail(
        **_summary(s, _open_counts(session).get(s.id, 0)).model_dump(),
        fields={f: getattr(s, f) for f in EDITABLE_FIELDS},
        areas=sorted(a.code for a in s.areas),
        languages=sorted(lang.language for lang in s.languages),
        revisions=[
            {
                "version": r.version,
                "origin": r.origin,
                "actor": r.actor,
                "created_at": r.created_at,
                "snapshot": json.loads(r.snapshot),
            }
            for r in revisions
        ],
    )


@router.patch("/services/{service_id}", response_model=AdminService)
def edit_service(
    service_id: int,
    body: EditRequest,
    session: Session = Depends(get_session),
    who: Principal = Depends(require_editor),
) -> AdminService:
    changes = body.changes.model_dump(exclude_unset=True)
    scalar = {k: v for k, v in changes.items() if k in EDITABLE_FIELDS}
    before = session.execute(select(Service).where(Service.id == service_id)).scalar_one_or_none()
    if before is None:
        raise NotFound()
    # Edited content is no longer what a reviewer or source check approved.
    if before.review_state in ("human_reviewed", "source_checked"):
        scalar["review_state"] = "needs_recheck"
    s = _bump(session, service_id, body.expected_version, scalar)
    if "areas" in changes:
        session.execute(delete(ServiceArea).where(ServiceArea.service_id == s.id))
        for code in dict.fromkeys(changes["areas"]):
            area_type = "national" if code == "US" else ("county" if "-" in code else "state")
            session.add(ServiceArea(service_id=s.id, area_type=area_type, code=code))
    if "languages" in changes:
        session.execute(delete(ServiceLanguage).where(ServiceLanguage.service_id == s.id))
        for code in dict.fromkeys(changes["languages"]):
            session.add(ServiceLanguage(service_id=s.id, language=code))
    s.search_text = " ".join(filter(None, [s.name, s.organization.name, s.description, s.synonyms]))
    session.flush()
    session.refresh(s, ["areas", "languages"])
    _record(session, s, who, "service.edit", "edited", body.note, {"fields": sorted(changes)})
    return _summary(s, _open_counts(session).get(s.id, 0))


@router.post("/services/{service_id}/review", response_model=AdminService)
def mark_reviewed(
    service_id: int,
    body: ReviewRequest,
    session: Session = Depends(get_session),
    who: Principal = Depends(require_editor),
) -> AdminService:
    s = _bump(
        session,
        service_id,
        body.expected_version,
        {"review_state": "human_reviewed", "human_reviewed_at": datetime.now(UTC)},
    )
    _record(session, s, who, "service.review", "human_reviewed", body.note, {})
    return _summary(s, _open_counts(session).get(s.id, 0))


@router.post("/services/{service_id}/publication", response_model=AdminService)
def set_publication(
    service_id: int,
    body: PublicationRequest,
    session: Session = Depends(get_session),
    who: Principal = Depends(require_editor),
) -> AdminService:
    s = _bump(session, service_id, body.expected_version, {"publication_state": body.state})
    _record(
        session,
        s,
        who,
        "service.publication",
        f"publication_{body.state}",
        body.note,
        {"state": body.state},
    )
    return _summary(s, _open_counts(session).get(s.id, 0))


@router.get("/corrections", response_model=list[CorrectionItem])
def corrections(
    status: Literal["open", "resolved", "dismissed"] = "open",
    session: Session = Depends(get_session),
    who: Principal = Depends(require_editor),
) -> list[CorrectionItem]:
    rows = session.execute(
        select(CorrectionReport, Service.slug)
        .join(Service, Service.id == CorrectionReport.service_id)
        .where(CorrectionReport.status == status)
        .order_by(CorrectionReport.created_at.asc(), CorrectionReport.id.asc())
    ).all()
    return [
        CorrectionItem(
            id=c.id,
            service_id=c.service_id,
            service_slug=slug,
            field=c.field,
            message=c.message,
            status=c.status,
            created_at=c.created_at,
        )
        for c, slug in rows
    ]


@router.post("/corrections/{correction_id}", response_model=CorrectionItem)
def update_correction(
    correction_id: int,
    body: CorrectionUpdate,
    session: Session = Depends(get_session),
    who: Principal = Depends(require_editor),
) -> CorrectionItem:
    c = session.get(CorrectionReport, correction_id)
    if c is None:
        raise NotFound()
    c.status = body.status
    session.add(
        AdminAuditEvent(
            actor=who.subject,
            action="correction.update",
            target_type="correction",
            target_id=str(c.id),
            detail=json.dumps({"status": body.status}),
        )
    )
    session.commit()
    slug = session.execute(select(Service.slug).where(Service.id == c.service_id)).scalar_one()
    return CorrectionItem(
        id=c.id,
        service_id=c.service_id,
        service_slug=slug,
        field=c.field,
        message=c.message,
        status=c.status,
        created_at=c.created_at,
    )

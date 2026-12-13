"""Member plans, the guest-plan merge, and account data export and deletion (D-037).

Every query is scoped to the signed-in member's profile. An item or step that belongs to
someone else is reported exactly like one that does not exist (404), so IDs cannot be probed
Notes are private: they are never logged, and leave only through the
member's own export or are erased by their deletion request.

Steps for a saved service are built here from the stored listing, never taken from the
client, so a plan only ever shows provider text plus the member's own custom steps.
"""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, selectinload

from .auth import Principal, current_principal
from .config import Settings, get_settings
from .db import get_session
from .models import AppProfile, DocumentJob, MemberPlanItem, MemberPlanStep, Service

router = APIRouter(prefix="/v1/me", tags=["account"])

MAX_ITEMS = 100
MAX_CUSTOM_STEPS = 30

ProviderStepKind = Literal["contact", "requirement", "bring", "suggestion"]


class PlanError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


def _not_found() -> PlanError:
    return PlanError(404, "not_found", "Not found.")


# --- schemas ------------------------------------------------------------------------------


class StepOut(BaseModel):
    id: int
    kind: str
    text: str | None
    done: bool


class ItemOut(BaseModel):
    id: int
    slug: str
    name: str
    organization: str
    saved_version: int
    # "current": unchanged since saved; "changed": the listing was updated; "withdrawn": no
    # longer published; "removed": the listing no longer exists.
    status: Literal["current", "changed", "withdrawn", "removed"]
    phone: str | None
    checked_at: datetime | None
    note: str | None
    steps: list[StepOut]


class PlanOut(BaseModel):
    items: list[ItemOut]


class GuestStepIn(BaseModel):
    model_config = ConfigDict(extra="ignore")
    kind: ProviderStepKind
    text: str | None = Field(default=None, max_length=2000)
    done: bool = False


class GuestItemIn(BaseModel):
    model_config = ConfigDict(extra="ignore")
    slug: str = Field(max_length=160)
    steps: list[GuestStepIn] = Field(default_factory=list, max_length=40)


class MergeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[GuestItemIn] = Field(max_length=MAX_ITEMS)


class MergeOut(PlanOut):
    added: int
    already_saved: int
    skipped: list[str]  # slugs that are not (or no longer) published services


class ItemUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    note: str | None = Field(default=None, max_length=4000)
    position: int | None = Field(default=None, ge=0, le=MAX_ITEMS)


# Spaces are stripped before the length check, so a blank step is refused rather than saved.
StepText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class StepIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: StepText


class StepUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    done: bool | None = None
    text: StepText | None = None


# --- helpers ------------------------------------------------------------------------------


def provider_steps(s: Service) -> list[tuple[str, str | None]]:
    """The same steps the guest plan builds (apps/web/src/lib/plan.ts), from stored fields."""
    steps: list[tuple[str, str | None]] = []
    if s.eligibility:
        steps.append(("requirement", s.eligibility))
    steps += [("bring", text) for text in (s.what_to_bring or [])]
    steps.append(("contact", s.phone))
    steps.append(("suggestion", None))
    return steps


def _visible_service(session: Session, settings: Settings, slug: str) -> Service | None:
    return session.execute(
        select(Service)
        .where(
            Service.slug == slug,
            Service.publication_state == "published",
            Service.dataset.in_(settings.visible_datasets),
        )
        .options(selectinload(Service.organization))
    ).scalar_one_or_none()


def _items(session: Session, who: Principal) -> list[MemberPlanItem]:
    return list(
        session.execute(
            select(MemberPlanItem)
            .where(MemberPlanItem.profile_id == who.profile_id)
            .options(selectinload(MemberPlanItem.steps))
            .order_by(MemberPlanItem.position, MemberPlanItem.id)
        ).scalars()
    )


def _plan(session: Session, who: Principal, settings: Settings) -> PlanOut:
    items = _items(session, who)
    ids = [i.service_id for i in items if i.service_id is not None]
    live = {s.id: s for s in session.execute(select(Service).where(Service.id.in_(ids))).scalars()}
    out = []
    for item in items:
        s = live.get(item.service_id) if item.service_id is not None else None
        if s is None:
            status = "removed"
        elif s.publication_state != "published" or s.dataset not in settings.visible_datasets:
            status = "withdrawn"
        elif s.version != item.saved_version:
            status = "changed"
        else:
            status = "current"
        visible = status in ("current", "changed")
        out.append(
            ItemOut(
                id=item.id,
                slug=item.service_slug,
                name=item.service_name,
                organization=item.organization_name,
                saved_version=item.saved_version,
                status=status,  # type: ignore[arg-type]
                phone=s.phone if s and visible else None,
                checked_at=(s.human_reviewed_at or s.source_checked_at) if s and visible else None,
                note=item.note,
                steps=[
                    StepOut(id=st.id, kind=st.kind, text=st.text, done=st.done) for st in item.steps
                ],
            )
        )
    return PlanOut(items=out)


def _own_item(session: Session, who: Principal, slug: str) -> MemberPlanItem:
    item = session.execute(
        select(MemberPlanItem)
        .where(MemberPlanItem.profile_id == who.profile_id, MemberPlanItem.service_slug == slug)
        .options(selectinload(MemberPlanItem.steps))
    ).scalar_one_or_none()
    if item is None:
        raise _not_found()
    return item


def _own_step(session: Session, who: Principal, step_id: int) -> MemberPlanStep:
    step = session.execute(
        select(MemberPlanStep)
        .join(MemberPlanItem, MemberPlanItem.id == MemberPlanStep.item_id)
        .where(MemberPlanStep.id == step_id, MemberPlanItem.profile_id == who.profile_id)
    ).scalar_one_or_none()
    if step is None:
        raise _not_found()
    return step


def _new_item(session: Session, who: Principal, s: Service, position: int) -> MemberPlanItem:
    item = MemberPlanItem(
        profile_id=who.profile_id,
        service_id=s.id,
        service_slug=s.slug,
        service_name=s.name,
        organization_name=s.organization.name,
        saved_version=s.version,
        position=position,
    )
    item.steps = [
        MemberPlanStep(kind=kind, text=text, done=False, position=i)
        for i, (kind, text) in enumerate(provider_steps(s))
    ]
    session.add(item)
    return item


def _count(session: Session, who: Principal) -> int:
    return session.execute(
        select(func.count()).where(MemberPlanItem.profile_id == who.profile_id)
    ).scalar_one()


# --- endpoints ----------------------------------------------------------------------------


@router.get("/plan", response_model=PlanOut)
def get_plan(
    session: Session = Depends(get_session),
    who: Principal = Depends(current_principal),
    settings: Settings = Depends(get_settings),
) -> PlanOut:
    return _plan(session, who, settings)


@router.put("/plan/items/{slug}", response_model=PlanOut)
def save_item(
    slug: str,
    response: Response,
    session: Session = Depends(get_session),
    who: Principal = Depends(current_principal),
    settings: Settings = Depends(get_settings),
) -> PlanOut:
    """Save a service. Saving one already in the plan changes nothing (idempotent)."""
    existing = session.execute(
        select(MemberPlanItem.id).where(
            MemberPlanItem.profile_id == who.profile_id, MemberPlanItem.service_slug == slug
        )
    ).first()
    if existing is None:
        s = _visible_service(session, settings, slug)
        if s is None:
            raise _not_found()
        n = _count(session, who)
        if n >= MAX_ITEMS:
            raise PlanError(422, "plan_full", "Your plan has reached its size limit.")
        _new_item(session, who, s, n)
        session.commit()
        response.status_code = 201
    return _plan(session, who, settings)


@router.delete("/plan/items/{slug}", status_code=204)
def unsave_item(
    slug: str,
    session: Session = Depends(get_session),
    who: Principal = Depends(current_principal),
) -> Response:
    session.delete(_own_item(session, who, slug))
    session.commit()
    return Response(status_code=204)


@router.patch("/plan/items/{slug}", response_model=PlanOut)
def update_item(
    slug: str,
    body: ItemUpdate,
    session: Session = Depends(get_session),
    who: Principal = Depends(current_principal),
    settings: Settings = Depends(get_settings),
) -> PlanOut:
    item = _own_item(session, who, slug)
    changes = body.model_dump(exclude_unset=True)
    if "note" in changes:
        item.note = (body.note or "").strip() or None
    if "position" in changes and body.position is not None:
        items = _items(session, who)
        items.remove(next(i for i in items if i.id == item.id))
        items.insert(min(body.position, len(items)), item)
        for pos, it in enumerate(items):
            it.position = pos
    session.commit()
    return _plan(session, who, settings)


@router.post("/plan/items/{slug}/steps", response_model=PlanOut, status_code=201)
def add_step(
    slug: str,
    body: StepIn,
    session: Session = Depends(get_session),
    who: Principal = Depends(current_principal),
    settings: Settings = Depends(get_settings),
) -> PlanOut:
    item = _own_item(session, who, slug)
    custom = [s for s in item.steps if s.kind == "custom"]
    if len(custom) >= MAX_CUSTOM_STEPS:
        raise PlanError(422, "too_many_steps", "This item has reached its step limit.")
    position = max((s.position for s in item.steps), default=-1) + 1
    item.steps.append(MemberPlanStep(kind="custom", text=body.text.strip(), position=position))
    session.commit()
    return _plan(session, who, settings)


@router.patch("/plan/steps/{step_id}", response_model=PlanOut)
def update_step(
    step_id: int,
    body: StepUpdate,
    session: Session = Depends(get_session),
    who: Principal = Depends(current_principal),
    settings: Settings = Depends(get_settings),
) -> PlanOut:
    step = _own_step(session, who, step_id)
    if body.done is not None:
        step.done = body.done
    if body.text is not None:
        if step.kind != "custom":
            raise PlanError(
                422, "provider_step", "Steps copied from the provider cannot be edited."
            )
        step.text = body.text.strip()
    session.commit()
    return _plan(session, who, settings)


@router.delete("/plan/steps/{step_id}", status_code=204)
def delete_step(
    step_id: int,
    session: Session = Depends(get_session),
    who: Principal = Depends(current_principal),
) -> Response:
    step = _own_step(session, who, step_id)
    if step.kind != "custom":
        raise PlanError(422, "provider_step", "Steps copied from the provider cannot be removed.")
    session.delete(step)
    session.commit()
    return Response(status_code=204)


@router.post("/plan/merge", response_model=MergeOut)
def merge_guest_plan(
    body: MergeIn,
    session: Session = Depends(get_session),
    who: Principal = Depends(current_principal),
    settings: Settings = Depends(get_settings),
) -> MergeOut:
    """Merge a guest plan into the member's plan.

    Idempotent: services already saved are not duplicated, notes are never touched, and only
    completion ticks carry over (onto the matching provider step). Every service is checked on
    the server; ones that are not published and visible are skipped and reported. All or
    nothing: on any error nothing is saved and the client keeps the guest plan.
    """
    saved = {i.service_slug: i for i in _items(session, who)}
    # Resolve every service first, so a too-large merge is refused before anything is added.
    services: dict[str, Service | None] = {}
    for guest in body.items:
        if guest.slug not in saved and guest.slug not in services:
            services[guest.slug] = _visible_service(session, settings, guest.slug)
    new_count = sum(1 for s in services.values() if s is not None)
    if len(saved) + new_count > MAX_ITEMS:
        raise PlanError(422, "plan_full", "Your plan has reached its size limit.")

    added, already, skipped = 0, 0, []
    position = len(saved)
    for guest in body.items:
        item = saved.get(guest.slug)
        if item is None:
            s = services.get(guest.slug)
            if s is None:
                skipped.append(guest.slug)
                continue
            item = _new_item(session, who, s, position)
            saved[guest.slug] = item
            position += 1
            added += 1
        else:
            already += 1
        done = {(g.kind, g.text) for g in guest.steps if g.done}
        for step in item.steps:
            if (step.kind, step.text) in done:
                step.done = True
    session.commit()
    plan = _plan(session, who, settings)
    return MergeOut(items=plan.items, added=added, already_saved=already, skipped=skipped)


class ExportOut(BaseModel):
    exported_at: datetime
    account: dict
    plan: list[ItemOut]
    documents: list[dict]


@router.get("/export", response_model=ExportOut)
def export_my_data(
    response: Response,
    session: Session = Depends(get_session),
    who: Principal = Depends(current_principal),
    settings: Settings = Depends(get_settings),
) -> ExportOut:
    """Everything OpenAid stores about the signed-in member, as JSON."""
    profile = session.get(AppProfile, who.profile_id)
    docs = session.execute(
        select(DocumentJob).where(DocumentJob.owner_profile_id == who.profile_id)
    ).scalars()
    response.headers["Content-Disposition"] = 'attachment; filename="openaid-my-data.json"'
    return ExportOut(
        exported_at=datetime.now().astimezone(),
        account={
            "subject": who.subject,
            "role": who.role,
            "created_at": profile.created_at if profile else None,
        },
        plan=_plan(session, who, settings).items,
        documents=[
            {"id": d.id, "status": d.status, "kind": d.kind, "created_at": d.created_at}
            for d in docs
        ],
    )


@router.delete("/data", status_code=204)
def delete_my_data(
    session: Session = Depends(get_session),
    who: Principal = Depends(current_principal),
) -> Response:
    """Delete the member's plan and notes. Staff accounts keep their profile (and role).

    Uploaded documents have their own deletion flow (D-025), which also removes files.
    The sign-in account itself lives with the identity provider and is not deleted here.
    """
    session.execute(delete(MemberPlanItem).where(MemberPlanItem.profile_id == who.profile_id))
    if who.role == "member":
        has_docs = session.execute(
            select(func.count()).where(DocumentJob.owner_profile_id == who.profile_id)
        ).scalar_one()
        if not has_docs:
            session.execute(delete(AppProfile).where(AppProfile.id == who.profile_id))
    session.commit()
    return Response(status_code=204)

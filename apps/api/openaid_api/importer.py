"""Idempotent JSON and CSV import with row-level validation and dry-run.

Policy (docs/DECISIONS.md D-007):
- Rows are keyed by stable external_id. Re-importing identical data changes nothing.
- An import may never mark a record human_reviewed; only a reviewer action can.
- A human-reviewed or editor-changed record is never overwritten by an import. The row is reported
  as "needs_editor_review" instead.
- Every applied change writes an immutable resource_revisions snapshot.
"""

import csv
import hashlib
import io
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .assistant.chunks import reindex
from .models import (
    Organization,
    ResourceRevision,
    ReviewEvent,
    Service,
    ServiceArea,
    ServiceLanguage,
    ServiceLocation,
    ServiceSource,
    SourceDocument,
)
from .schemas import Category, DeliveryMode, FeeStatus

AREA_PATTERN = r"^(US|IL|IL-[a-z]+)$"


class SourceRow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str
    url: str = Field(pattern=r"^https://")
    publisher: str
    retrieved_at: datetime | None = None
    usage_notes: str | None = None


class OrgRow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    external_id: str
    name: str
    website: str | None = None


class LocationRow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str | None = None
    address: str
    city: str
    county_code: str | None = Field(default=None, pattern=AREA_PATTERN)
    hours: str | None = None
    # Illinois bounds: a point outside them is a geocoding error, not an office.
    latitude: float | None = Field(default=None, ge=36.9, le=42.6)
    longitude: float | None = Field(default=None, ge=-91.6, le=-87.0)


class ServiceSourceRow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: str
    excerpt: str | None = None
    supports: str | None = None


class ServiceRow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    external_id: str = Field(min_length=3, max_length=120)
    slug: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=160)
    organization: str
    name: str = Field(min_length=3, max_length=300)
    description: str = Field(min_length=10)
    description_es: str | None = None
    categories: list[Category] = Field(min_length=1)
    delivery_modes: list[DeliveryMode] = Field(default_factory=list)
    fee_status: FeeStatus = "unknown"
    fee_details: str | None = None
    eligibility: str | None = None
    what_to_bring: list[str] | None = None
    phone: str | None = None
    email: str | None = None
    url: str | None = Field(default=None, pattern=r"^https://")
    synonyms: str | None = None
    publication_state: Literal["draft", "published", "archived"] = "draft"
    review_state: Literal["unreviewed", "source_checked", "needs_recheck"] = "unreviewed"
    source_retrieved_at: datetime | None = None
    source_checked_at: datetime | None = None
    link_checked_at: datetime | None = None
    areas: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    locations: list[LocationRow] = Field(default_factory=list)
    sources: list[ServiceSourceRow] = Field(default_factory=list)

    @field_validator("areas")
    @classmethod
    def _areas(cls, v: list[str]) -> list[str]:
        for code in v:
            if not re.match(AREA_PATTERN, code):
                raise ValueError(f"invalid area code {code!r}")
        return v

    @field_validator("languages")
    @classmethod
    def _langs(cls, v: list[str]) -> list[str]:
        for code in v:
            if not re.match(r"^[a-z]{2,3}$", code):
                raise ValueError(f"invalid language code {code!r}")
        return v


@dataclass
class RowResult:
    row: int
    external_id: str | None
    outcome: Literal["created", "updated", "unchanged", "invalid", "needs_editor_review"]
    errors: list[str] = field(default_factory=list)


@dataclass
class ImportReport:
    dataset: str
    dry_run: bool
    rows: list[RowResult] = field(default_factory=list)

    def summary(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for r in self.rows:
            out[r.outcome] = out.get(r.outcome, 0) + 1
        return out

    def error_csv(self) -> str:
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["row", "external_id", "outcome", "errors"])
        for r in self.rows:
            if r.outcome in ("invalid", "needs_editor_review"):
                w.writerow([r.row, r.external_id or "", r.outcome, " | ".join(r.errors)])
        return buf.getvalue()


EDITABLE = (
    "name description description_es categories delivery_modes fee_status fee_details "
    "eligibility what_to_bring phone email url synonyms publication_state review_state "
    "source_retrieved_at source_checked_at link_checked_at"
).split()


def _snapshot(row: ServiceRow) -> str:
    data = row.model_dump(mode="json")
    return json.dumps(data, sort_keys=True, ensure_ascii=False)


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def import_payload(session: Session, payload: dict[str, Any], *, dry_run: bool) -> ImportReport:
    dataset = payload.get("dataset")
    if dataset not in ("real", "demo", "perf"):
        raise ValueError("payload.dataset must be one of real, demo, perf")
    report = ImportReport(dataset=dataset, dry_run=dry_run)

    sources: dict[str, SourceDocument] = {}
    for raw in payload.get("sources", []):
        src = SourceRow.model_validate(raw)
        existing = (
            session.execute(
                select(SourceDocument)
                .where(SourceDocument.canonical_url == src.url)
                .order_by(SourceDocument.version.desc())
            )
            .scalars()
            .first()
        )
        if existing is None:
            existing = SourceDocument(
                canonical_url=src.url,
                publisher=src.publisher,
                retrieved_at=src.retrieved_at,
                usage_notes=src.usage_notes,
                dataset=dataset,
                version=1,
            )
            session.add(existing)
        sources[src.key] = existing

    orgs: dict[str, Organization] = {}
    for raw in payload.get("organizations", []):
        org_row = OrgRow.model_validate(raw)
        org = session.execute(
            select(Organization).where(Organization.external_id == org_row.external_id)
        ).scalar_one_or_none()
        if org is None:
            org = Organization(external_id=org_row.external_id, dataset=dataset)
            session.add(org)
        org.name, org.website = org_row.name, org_row.website
        orgs[org_row.external_id] = org
    session.flush()

    for i, raw in enumerate(payload.get("services", []), start=1):
        ext = raw.get("external_id") if isinstance(raw, dict) else None
        try:
            row = ServiceRow.model_validate(raw)
        except ValidationError as exc:
            errs = [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()]
            report.rows.append(RowResult(i, ext, "invalid", errs))
            continue
        problems = []
        if row.organization not in orgs:
            problems.append(f"organization: unknown organization {row.organization!r}")
        for link in row.sources:
            if link.source not in sources:
                problems.append(f"sources: unknown source key {link.source!r}")
        if dataset == "real" and row.publication_state == "published" and not row.sources:
            problems.append("sources: a real published record needs at least one source")
        if problems:
            report.rows.append(RowResult(i, ext, "invalid", problems))
            continue
        result = _apply(session, row, orgs, sources, dataset)
        result.row = i
        report.rows.append(result)

    if dry_run:
        session.rollback()
    else:
        reindex(session)
        session.commit()
    return report


def _apply(
    session: Session,
    row: ServiceRow,
    orgs: dict[str, Organization],
    sources: dict[str, SourceDocument],
    dataset: str,
) -> RowResult:
    snapshot = _snapshot(row)
    service = session.execute(
        select(Service)
        .where(Service.external_id == row.external_id)
        .options(selectinload(Service.areas), selectinload(Service.languages))
    ).scalar_one_or_none()

    if service is not None:
        if service.dataset != dataset:
            return RowResult(
                0, row.external_id, "invalid", ["dataset: record belongs to another dataset"]
            )
        last = session.execute(
            select(ResourceRevision.snapshot, ResourceRevision.origin)
            .where(ResourceRevision.service_id == service.id)
            .order_by(ResourceRevision.version.desc())
            .limit(1)
        ).first()
        if last is not None and last.origin == "import" and _hash(last.snapshot) == _hash(snapshot):
            return RowResult(0, row.external_id, "unchanged")
        if last is not None and last.origin == "editor":
            return RowResult(
                0,
                row.external_id,
                "needs_editor_review",
                ["record has editor changes; import will not overwrite them"],
            )
        if service.review_state == "human_reviewed":
            return RowResult(
                0,
                row.external_id,
                "needs_editor_review",
                ["record is human-reviewed; import will not overwrite it"],
            )
        outcome: Literal["created", "updated"] = "updated"
        service.version += 1
        # Delete old areas/languages first: the unit of work inserts before it deletes, so
        # re-adding an unchanged code would hit uq_service_area / uq_service_language.
        service.areas.clear()
        service.languages.clear()
        session.flush()
    else:
        service = Service(external_id=row.external_id, dataset=dataset, version=1)
        session.add(service)
        outcome = "created"

    service.slug = row.slug
    service.organization = orgs[row.organization]
    for name in EDITABLE:
        setattr(service, name, getattr(row, name))
    service.search_text = " ".join(
        filter(None, [row.name, orgs[row.organization].name, row.description, row.synonyms])
    )
    service.areas = [
        ServiceArea(area_type=_area_type(code), code=code) for code in dict.fromkeys(row.areas)
    ]
    service.languages = [ServiceLanguage(language=code) for code in dict.fromkeys(row.languages)]
    service.locations = [ServiceLocation(**loc.model_dump()) for loc in row.locations]
    service.sources = [
        ServiceSource(source=sources[link.source], excerpt=link.excerpt, supports=link.supports)
        for link in row.sources
    ]
    session.flush()
    session.add(
        ResourceRevision(
            service_id=service.id,
            version=service.version,
            snapshot=snapshot,
            origin="import",
            actor="importer",
        )
    )
    session.add(
        ReviewEvent(
            service_id=service.id,
            kind="imported",
            actor="importer",
            actor_type="system",
            note=f"dataset={dataset}",
        )
    )
    return RowResult(0, row.external_id, outcome)


def _area_type(code: str) -> str:
    if code == "US":
        return "national"
    if "-" in code:
        return "county"
    return "state"


def load_file(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


# --- CSV ---------------------------------------------------------------------

CSV_LIST_SEPARATOR = "|"
CSV_COLUMNS = (
    "external_id slug org_external_id org_name org_website name description description_es "
    "categories delivery_modes fee_status fee_details eligibility what_to_bring phone email url "
    "synonyms publication_state review_state source_retrieved_at source_checked_at link_checked_at "
    "areas languages location_label location_address location_city location_county location_hours "
    "source_url source_publisher source_excerpt source_supports"
).split()
_CSV_LISTS = {"categories", "delivery_modes", "what_to_bring", "areas", "languages"}


def csv_to_payload(text: str, dataset: str) -> dict[str, Any]:
    """Maps a flat CSV (one service per row) onto the JSON payload shape.

    List cells use "|" as separator. Empty cells mean unknown, never a default value.
    """
    reader = csv.DictReader(io.StringIO(text))
    missing = [
        c
        for c in ("external_id", "slug", "org_external_id", "org_name", "name")
        if c not in (reader.fieldnames or [])
    ]
    if missing:
        raise ValueError(f"CSV is missing required columns: {', '.join(missing)}")
    unknown = sorted(set(reader.fieldnames or []) - set(CSV_COLUMNS))
    if unknown:
        raise ValueError(f"CSV has unknown columns: {', '.join(unknown)}")

    orgs: dict[str, dict[str, Any]] = {}
    sources: dict[str, dict[str, Any]] = {}
    services: list[dict[str, Any]] = []
    for raw in reader:
        cell = {k: (v or "").strip() for k, v in raw.items() if k}
        org_id = cell.get("org_external_id", "")
        if org_id:
            orgs.setdefault(
                org_id,
                {
                    "external_id": org_id,
                    "name": cell.get("org_name", ""),
                    "website": cell.get("org_website") or None,
                },
            )
        row: dict[str, Any] = {}
        for key in EDITABLE + ["external_id", "slug"]:
            value = cell.get(key, "")
            if key in _CSV_LISTS:
                row[key] = [p.strip() for p in value.split(CSV_LIST_SEPARATOR) if p.strip()]
            elif value:
                row[key] = value
        if row.get("what_to_bring") == []:
            row["what_to_bring"] = None
        for key in ("areas", "languages"):
            row[key] = [p.strip() for p in cell.get(key, "").split(CSV_LIST_SEPARATOR) if p.strip()]
        row["organization"] = org_id
        if cell.get("location_address"):
            row["locations"] = [
                {
                    "label": cell.get("location_label") or None,
                    "address": cell["location_address"],
                    "city": cell.get("location_city", ""),
                    "county_code": cell.get("location_county") or None,
                    "hours": cell.get("location_hours") or None,
                }
            ]
        if cell.get("source_url"):
            key = cell["source_url"]
            sources.setdefault(
                key,
                {
                    "key": key,
                    "url": key,
                    "publisher": cell.get("source_publisher", ""),
                    "retrieved_at": cell.get("source_retrieved_at") or None,
                },
            )
            row["sources"] = [
                {
                    "source": key,
                    "excerpt": cell.get("source_excerpt") or None,
                    "supports": cell.get("source_supports") or None,
                }
            ]
        services.append(row)
    return {
        "dataset": dataset,
        "sources": list(sources.values()),
        "organizations": list(orgs.values()),
        "services": services,
    }

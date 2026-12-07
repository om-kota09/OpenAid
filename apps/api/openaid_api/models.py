"""Relational model.

Invariants encoded here (docs/DECISIONS.md):
- Organizations are separate from the services they offer.
- Office location (service_locations) is separate from coverage (service_areas).
- A service with no service_areas rows has UNKNOWN coverage, not "everywhere".
- A service with no service_languages rows has UNKNOWN languages, not "English only".
- fee_status "unknown" is never rendered as free.
- publication_state and review_state are independent columns.
- dataset separates real, demo (synthetic) and perf (synthetic load) records.
"""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

CATEGORIES = (
    "legal",
    "health",
    "employment",
    "language_learning",
    "housing",
    "food",
    "benefits",
    "safety",
)
DELIVERY_MODES = ("in_person", "phone", "online")
FEE_STATUSES = ("free", "sliding_scale", "fees_vary", "paid", "unknown")
PUBLICATION_STATES = ("draft", "published", "archived")
REVIEW_STATES = ("unreviewed", "source_checked", "human_reviewed", "needs_recheck")
DATASETS = ("real", "demo", "perf")
AREA_TYPES = ("county", "state", "national")


def _in(col: str, values: tuple[str, ...]) -> str:
    return f"{col} IN (" + ", ".join(f"'{v}'" for v in values) + ")"


class Base(DeclarativeBase):
    pass


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(primary_key=True)
    external_id: Mapped[str] = mapped_column(String(120), unique=True)
    name: Mapped[str] = mapped_column(String(300))
    website: Mapped[str | None] = mapped_column(Text)
    dataset: Mapped[str] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    services: Mapped[list["Service"]] = relationship(back_populates="organization")

    __table_args__ = (CheckConstraint(_in("dataset", DATASETS), name="ck_org_dataset"),)


class Service(Base):
    __tablename__ = "services"

    id: Mapped[int] = mapped_column(primary_key=True)
    external_id: Mapped[str] = mapped_column(String(120), unique=True)
    slug: Mapped[str] = mapped_column(String(160), unique=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"))
    name: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text)
    # Provider-supplied Spanish description when the source publishes one. Never machine output.
    description_es: Mapped[str | None] = mapped_column(Text)
    categories: Mapped[list[str]] = mapped_column(ARRAY(String(40)))
    delivery_modes: Mapped[list[str]] = mapped_column(ARRAY(String(20)), default=list)
    fee_status: Mapped[str] = mapped_column(String(20), default="unknown")
    fee_details: Mapped[str | None] = mapped_column(Text)
    eligibility: Mapped[str | None] = mapped_column(Text)
    what_to_bring: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    phone: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str | None] = mapped_column(String(200))
    url: Mapped[str | None] = mapped_column(Text)
    synonyms: Mapped[str | None] = mapped_column(Text)
    search_text: Mapped[str] = mapped_column(Text, default="")
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('english', coalesce(search_text, '')), 'A') || "
            "setweight(to_tsvector('spanish', coalesce(description_es, '') || ' ' || "
            "coalesce(synonyms, '')), 'B') || "
            "setweight(to_tsvector('simple', coalesce(search_text, '') || ' ' || "
            "coalesce(description_es, '')), 'C')",
            persisted=True,
        ),
    )
    publication_state: Mapped[str] = mapped_column(String(20), default="draft")
    review_state: Mapped[str] = mapped_column(String(20), default="unreviewed")
    dataset: Mapped[str] = mapped_column(String(10))
    version: Mapped[int] = mapped_column(Integer, default=1)
    # Separate timestamps: retrieval, link check, automated source check, human review.
    source_retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    link_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    human_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    organization: Mapped[Organization] = relationship(back_populates="services")
    locations: Mapped[list["ServiceLocation"]] = relationship(cascade="all, delete-orphan")
    areas: Mapped[list["ServiceArea"]] = relationship(cascade="all, delete-orphan")
    languages: Mapped[list["ServiceLanguage"]] = relationship(cascade="all, delete-orphan")
    sources: Mapped[list["ServiceSource"]] = relationship(cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint(_in("fee_status", FEE_STATUSES), name="ck_service_fee_status"),
        CheckConstraint(
            _in("publication_state", PUBLICATION_STATES), name="ck_service_publication"
        ),
        CheckConstraint(_in("review_state", REVIEW_STATES), name="ck_service_review"),
        CheckConstraint(_in("dataset", DATASETS), name="ck_service_dataset"),
        CheckConstraint(
            "review_state <> 'human_reviewed' OR human_reviewed_at IS NOT NULL",
            name="ck_service_human_review_has_timestamp",
        ),
        Index("ix_services_search_vector", "search_vector", postgresql_using="gin"),
        Index("ix_services_categories", "categories", postgresql_using="gin"),
        Index("ix_services_public", "dataset", "publication_state"),
    )


class ServiceLocation(Base):
    """A physical office. Never used to infer coverage."""

    __tablename__ = "service_locations"

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(
        ForeignKey("services.id", ondelete="CASCADE"), index=True
    )
    label: Mapped[str | None] = mapped_column(String(200))
    address: Mapped[str] = mapped_column(Text)
    city: Mapped[str] = mapped_column(String(120))
    county_code: Mapped[str | None] = mapped_column(String(40))
    hours: Mapped[str | None] = mapped_column(Text)
    # From the Census Geocoder when it matched the address in the same city (D-038).
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)


class ServiceArea(Base):
    """Where the provider says the service is available."""

    __tablename__ = "service_areas"

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id", ondelete="CASCADE"))
    area_type: Mapped[str] = mapped_column(String(20))
    # county: "IL-cook"; state: "IL"; national: "US"
    code: Mapped[str] = mapped_column(String(40))

    __table_args__ = (
        CheckConstraint(_in("area_type", AREA_TYPES), name="ck_area_type"),
        UniqueConstraint("service_id", "code", name="uq_service_area"),
        Index("ix_service_areas_code", "code", "service_id"),
    )


class ServiceLanguage(Base):
    """Languages the PROVIDER lists for the service (not UI or translation languages)."""

    __tablename__ = "service_languages"

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id", ondelete="CASCADE"))
    language: Mapped[str] = mapped_column(String(20))
    note: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        UniqueConstraint("service_id", "language", name="uq_service_language"),
        Index("ix_service_languages_lang", "language", "service_id"),
    )


class SourceDocument(Base):
    __tablename__ = "source_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    canonical_url: Mapped[str] = mapped_column(Text)
    publisher: Mapped[str] = mapped_column(String(300))
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    upstream_modified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    content_hash: Mapped[str | None] = mapped_column(String(80))
    usage_notes: Mapped[str | None] = mapped_column(Text)
    dataset: Mapped[str] = mapped_column(String(10))
    version: Mapped[int] = mapped_column(Integer, default=1)

    __table_args__ = (
        UniqueConstraint("canonical_url", "version", name="uq_source_version"),
        CheckConstraint(_in("dataset", DATASETS), name="ck_source_dataset"),
    )


class ServiceSource(Base):
    __tablename__ = "service_sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(
        ForeignKey("services.id", ondelete="CASCADE"), index=True
    )
    source_id: Mapped[int] = mapped_column(ForeignKey("source_documents.id"))
    excerpt: Mapped[str | None] = mapped_column(Text)
    supports: Mapped[str | None] = mapped_column(String(200))

    source: Mapped[SourceDocument] = relationship()


class ResourceRevision(Base):
    """Immutable snapshot of a service's editable fields at each version."""

    __tablename__ = "resource_revisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id", ondelete="CASCADE"))
    version: Mapped[int] = mapped_column(Integer)
    snapshot: Mapped[str] = mapped_column(Text)  # JSON
    origin: Mapped[str] = mapped_column(String(40))  # import | editor
    actor: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (UniqueConstraint("service_id", "version", name="uq_revision_version"),)


class ReviewEvent(Base):
    """Only a human reviewer may create kind='human_reviewed'. Import jobs cannot (see importer)."""

    __tablename__ = "review_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(
        ForeignKey("services.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(40))
    actor: Mapped[str] = mapped_column(String(200))
    actor_type: Mapped[str] = mapped_column(String(20))  # human | system
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint(
            "kind <> 'human_reviewed' OR actor_type = 'human'", name="ck_review_human_only"
        ),
    )


class CorrectionReport(Base):
    __tablename__ = "correction_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(
        ForeignKey("services.id", ondelete="CASCADE"), index=True
    )
    field: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RateLimitBucket(Base):
    __tablename__ = "rate_limit_buckets"

    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    window_start: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    count: Mapped[int] = mapped_column(Integer, default=0)

    __table_args__ = (Index("ix_rate_limit_window", "window_start"),)


ROLES = ("member", "editor", "admin")


class AppProfile(Base):
    """Profile linked to an identity-provider subject. Roles live here, never in tokens."""

    __tablename__ = "app_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    auth_subject: Mapped[str] = mapped_column(String(200), unique=True)
    role: Mapped[str] = mapped_column(String(20), default="member")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (CheckConstraint(_in("role", ROLES), name="ck_profile_role"),)


class AdminAuditEvent(Base):
    __tablename__ = "admin_audit_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[str] = mapped_column(String(200))  # auth subject, or "cli:<operator>"
    action: Mapped[str] = mapped_column(String(60))
    target_type: Mapped[str] = mapped_column(String(40))
    target_id: Mapped[str] = mapped_column(String(120))
    detail: Mapped[str | None] = mapped_column(Text)  # JSON
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("ix_audit_target", "target_type", "target_id"),)


CHUNK_SECTIONS = ("overview", "eligibility", "fees", "what_to_bring", "languages", "coverage")


class ServiceChunk(Base):
    """Retrieval unit for the assistant: one section of one service at one version.

    Chunks carry the service version they were built from; retrieval only uses chunks whose
    version matches the live service, so edited or withdrawn content is never served stale.
    """

    __tablename__ = "service_chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id", ondelete="CASCADE"))
    service_version: Mapped[int] = mapped_column(Integer)
    section: Mapped[str] = mapped_column(String(40))
    # Language of the chunk text: "en" for provider English, "es" for provider-published Spanish.
    locale: Mapped[str] = mapped_column(String(5))
    text: Mapped[str] = mapped_column(Text)
    # Accent-folded text plus search-only keywords (synonyms). Never shown or quoted.
    # Stemmed in the chunk's own language plus unstemmed ("simple"), so an English stemmer
    # never runs over Spanish text or the other way round.
    search_text: Mapped[str] = mapped_column(Text)
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "CASE WHEN locale = 'es' THEN to_tsvector('spanish', search_text) "
            "ELSE to_tsvector('english', search_text) END || to_tsvector('simple', search_text)",
            persisted=True,
        ),
    )

    __table_args__ = (
        CheckConstraint(_in("section", CHUNK_SECTIONS), name="ck_chunk_section"),
        UniqueConstraint("service_id", "section", "locale", name="uq_chunk_section"),
        Index("ix_service_chunks_vector", "search_vector", postgresql_using="gin"),
    )


class ProviderUsage(Base):
    """Daily call and token accounting per answer provider, reserved before each call."""

    __tablename__ = "provider_usage"

    provider: Mapped[str] = mapped_column(String(60), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    calls: Mapped[int] = mapped_column(Integer, default=0)
    tokens: Mapped[int] = mapped_column(Integer, default=0)


DOCUMENT_KINDS = ("pdf", "png", "jpeg", "text")
DOCUMENT_STATES = (
    "queued",
    "extracting",
    "awaiting_review",
    "explaining",
    "ready",
    "failed",
    "cancellation_requested",
    "cancelled",
    "deletion_pending",
    "deleted",
    "expired",
)


class DocumentJob(Base):
    """One uploaded document and its processing job.

    The row is the authoritative status. Content lives in private storage (object_key) and
    in the extracted/review/explanation columns; deletion clears all of them. Workers write
    results only while they hold the current lease_token, so a late or duplicate worker
    cannot bring back deleted or cancelled content.
    """

    __tablename__ = "document_jobs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)  # random, unguessable
    owner_profile_id: Mapped[int] = mapped_column(ForeignKey("app_profiles.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(30))
    kind: Mapped[str] = mapped_column(String(10))
    byte_size: Mapped[int] = mapped_column(Integer)
    page_count: Mapped[int | None] = mapped_column(Integer)
    # Content fingerprint for de-duplicating repeated uploads; cleared on deletion.
    sha256: Mapped[str | None] = mapped_column(String(64))
    object_key: Mapped[str | None] = mapped_column(String(64))
    consent_version: Mapped[str] = mapped_column(String(20))
    consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    extracted: Mapped[dict | None] = mapped_column(JSONB)
    review: Mapped[dict | None] = mapped_column(JSONB)
    explanation: Mapped[dict | None] = mapped_column(JSONB)
    error_code: Mapped[str | None] = mapped_column(String(40))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    lease_token: Mapped[str | None] = mapped_column(String(32))
    lease_owner: Mapped[str | None] = mapped_column(String(80))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(_in("status", DOCUMENT_STATES), name="ck_document_status"),
        CheckConstraint(_in("kind", DOCUMENT_KINDS), name="ck_document_kind"),
        Index("ix_document_jobs_claim", "status", "available_at"),
        Index("ix_document_jobs_owner", "owner_profile_id", "created_at"),
        Index("ix_document_jobs_expiry", "expires_at"),
    )


PLAN_STEP_KINDS = ("contact", "requirement", "bring", "suggestion", "custom")


class MemberPlanItem(Base):
    """A service a member saved to their plan (D-037).

    Keeps the service version it was saved at, so the plan can warn when the listing changed.
    The name and organization are copied so the item and its notes survive even if the
    service row is ever removed (the link is then null and the plan says so).
    """

    __tablename__ = "member_plan_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("app_profiles.id", ondelete="CASCADE"))
    service_id: Mapped[int | None] = mapped_column(
        ForeignKey("services.id", ondelete="SET NULL"), nullable=True
    )
    service_slug: Mapped[str] = mapped_column(String(160))
    service_name: Mapped[str] = mapped_column(String(300))
    organization_name: Mapped[str] = mapped_column(String(300))
    saved_version: Mapped[int] = mapped_column(Integer)
    position: Mapped[int] = mapped_column(Integer, default=0)
    # Private, optional. Never logged; exported and deleted with the member's data.
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    steps: Mapped[list["MemberPlanStep"]] = relationship(
        cascade="all, delete-orphan", order_by="MemberPlanStep.position"
    )

    __table_args__ = (
        UniqueConstraint("profile_id", "service_slug", name="uq_plan_item_service"),
        Index("ix_plan_items_profile", "profile_id", "position"),
    )


class MemberPlanStep(Base):
    __tablename__ = "member_plan_steps"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("member_plan_items.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(20))
    # Provider text copied when saved (never generated), or the member's own words for "custom".
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    position: Mapped[int] = mapped_column(Integer, default=0)

    __table_args__ = (CheckConstraint(_in("kind", PLAN_STEP_KINDS), name="ck_plan_step_kind"),)

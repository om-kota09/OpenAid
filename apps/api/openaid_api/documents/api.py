"""Document endpoints. Signed-in owners only; every other caller gets 401, 403 or 404.

Uploads are the raw request body (no multipart parser), with the type in Content-Type and
the consent version as a query parameter. Nothing about the file name is stored.
"""

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import Principal, current_principal
from ..config import Settings, get_settings
from ..db import get_session
from ..models import DocumentJob
from . import jobs
from .extract import ocr_engine
from .storage import LocalStorage
from .validate import Rejected, check

router = APIRouter(prefix="/v1/documents", tags=["documents"])

# Bump when the notice text changes, so consent always names what the person read.
NOTICE_VERSION = "2026-09-29"
# The notice says images are read, so accepting it is a different consent (D-031).
NOTICE_VERSION_OCR = "2026-09-30-ocr"


def ocr_available(settings: Settings) -> bool:
    return ocr_engine(settings.documents_ocr_languages) is not None


def notice_version(settings: Settings) -> str:
    return NOTICE_VERSION_OCR if ocr_available(settings) else NOTICE_VERSION


class DocumentError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


def get_document_settings() -> Settings:
    return get_settings()


def get_storage(settings: Settings = Depends(get_document_settings)) -> LocalStorage:
    return LocalStorage(settings.documents_storage_dir)


def enabled(settings: Settings = Depends(get_document_settings)) -> Settings:
    if not settings.documents_enabled:
        raise DocumentError(503, "documents_unavailable", "Document help is not available.")
    return settings


class Notice(BaseModel):
    enabled: bool
    notice_version: str
    processed: list[str]
    external_providers: list[str]
    retention_hours: int
    max_megabytes: int
    max_pages: int
    accepted_types: list[str]
    limits_of_deletion: str


class DateFact(BaseModel):
    text: str
    page: int
    excerpt: str
    ambiguous: bool


class RequestFact(BaseModel):
    page: int
    excerpt: str


class UnclearPage(BaseModel):
    page: int
    reason: str


class Explanation(BaseModel):
    method: Literal["local-rules"]
    interpretation: None
    dates: list[DateFact]
    requests: list[RequestFact]
    unclear: list[UnclearPage]
    questions: list[str]
    pages: int


class SensitiveFinding(BaseModel):
    type: str
    page: int
    count: int


class ReviewInfo(BaseModel):
    sensitive: list[SensitiveFinding]
    low_text_pages: list[int]


class PageText(BaseModel):
    page: int
    text: str
    low_text: bool
    # Read from an image by OCR: may contain misread words or numbers.
    ocr: bool = False


class DocumentOut(BaseModel):
    id: str
    status: str
    kind: str
    byte_size: int
    page_count: int | None
    error_code: str | None
    created_at: datetime
    expires_at: datetime
    deleted_at: datetime | None
    pages: list[PageText] | None = None
    review: ReviewInfo | None = None
    explanation: Explanation | None = None


def _out(job: DocumentJob) -> DocumentOut:
    readable = job.status not in jobs.GONE_STATES
    return DocumentOut(
        id=job.id,
        status=job.status,
        kind=job.kind,
        byte_size=job.byte_size,
        page_count=job.page_count,
        error_code=job.error_code,
        created_at=job.created_at,
        expires_at=job.expires_at,
        deleted_at=job.deleted_at,
        pages=(job.extracted or {}).get("pages") if readable and job.extracted else None,
        review=job.review if readable else None,
        explanation=job.explanation if readable else None,
    )


def _owned(session: Session, principal: Principal, job_id: str, lock: bool = False) -> DocumentJob:
    stmt = select(DocumentJob).where(
        DocumentJob.id == job_id, DocumentJob.owner_profile_id == principal.profile_id
    )
    job = session.execute(stmt.with_for_update() if lock else stmt).scalar_one_or_none()
    if job is None:  # someone else's job looks exactly like a missing one
        raise DocumentError(404, "not_found", "Not found.")
    return job


@router.get("/notice", response_model=Notice)
def notice(settings: Settings = Depends(get_document_settings)) -> Notice:
    return Notice(
        enabled=settings.documents_enabled,
        notice_version=notice_version(settings),
        processed=[
            "The file you upload, stored privately under a random name.",
            "Text read from it on OpenAid's own servers. Photos and scans are read with text "
            "recognition (OCR) on the same servers, which can misread words and numbers."
            if ocr_available(settings)
            else "Text read from it on OpenAid's own servers. Images are not read (no OCR yet).",
            "A list of dates, requests and possible personal numbers, for you to review.",
        ],
        external_providers=[],
        retention_hours=settings.documents_retention_hours,
        max_megabytes=settings.documents_max_bytes // (1024 * 1024),
        max_pages=settings.documents_max_pages,
        accepted_types=["application/pdf", "image/png", "image/jpeg", "text/plain"],
        limits_of_deletion=(
            "Deleting removes the file and everything read from it from active application "
            "storage. Database backups follow the hosting provider's backup retention."
        ),
    )


@router.post("", response_model=DocumentOut, status_code=201)
async def upload(
    request: Request,
    consent_version: str = Query(max_length=20),
    session: Session = Depends(get_session),
    principal: Principal = Depends(current_principal),
    settings: Settings = Depends(enabled),
    storage: LocalStorage = Depends(get_storage),
) -> DocumentOut:
    if consent_version != notice_version(settings):
        raise DocumentError(
            422, "consent_required", "Please read and accept the current notice first."
        )
    declared_length = request.headers.get("content-length")
    if declared_length and declared_length.isdigit():
        if int(declared_length) > settings.documents_max_bytes:
            raise DocumentError(413, "file_too_large", "The file is larger than the limit.")
    body = bytearray()
    async for part in request.stream():
        body.extend(part)
        if len(body) > settings.documents_max_bytes:
            raise DocumentError(413, "file_too_large", "The file is larger than the limit.")
    data = bytes(body)
    try:
        checked = check(
            data,
            request.headers.get("content-type", ""),
            max_bytes=settings.documents_max_bytes,
            max_pixels=settings.documents_max_pixels,
        )
    except Rejected as exc:
        status = 413 if exc.code in ("file_too_large", "image_too_large") else 415
        if exc.code in ("empty_file", "malformed_file"):
            status = 422
        raise DocumentError(status, exc.code, exc.message) from None

    at = jobs.now()
    since = at - timedelta(days=1)
    recent = session.execute(
        select(func.count())
        .select_from(DocumentJob)
        .where(
            DocumentJob.owner_profile_id == principal.profile_id, DocumentJob.created_at >= since
        )
    ).scalar_one()
    if recent >= settings.documents_daily_per_user:
        raise DocumentError(429, "quota_reached", "You have reached today's document limit.")

    digest = hashlib.sha256(data).hexdigest()
    existing = session.execute(
        select(DocumentJob).where(
            DocumentJob.owner_profile_id == principal.profile_id,
            DocumentJob.sha256 == digest,
            DocumentJob.status.in_(jobs.ACTIVE_STATES),
        )
    ).scalar_one_or_none()
    if existing is not None:  # a repeated upload reuses the job instead of processing twice
        return _out(existing)

    key = storage.put(data)
    job = DocumentJob(
        id=secrets.token_hex(16),
        owner_profile_id=principal.profile_id,
        status="queued",
        kind=checked.kind,
        byte_size=len(data),
        sha256=digest,
        object_key=key,
        consent_version=consent_version,
        consent_at=at,
        attempts=0,
        available_at=at,
        created_at=at,
        updated_at=at,
        expires_at=at + timedelta(hours=settings.documents_retention_hours),
    )
    session.add(job)
    try:
        session.commit()
    except Exception:
        session.rollback()
        storage.delete(key)
        raise
    return _out(job)


@router.get("", response_model=list[DocumentOut])
def list_documents(
    session: Session = Depends(get_session),
    principal: Principal = Depends(current_principal),
    _: Settings = Depends(enabled),
) -> list[DocumentOut]:
    rows = session.execute(
        select(DocumentJob)
        .where(
            DocumentJob.owner_profile_id == principal.profile_id,
            DocumentJob.status.not_in(("deleted", "expired", "cancelled")),
        )
        .order_by(DocumentJob.created_at.desc())
        .limit(50)
    ).scalars()
    return [_out(job).model_copy(update={"pages": None}) for job in rows]


@router.get("/{job_id}", response_model=DocumentOut)
def get_document(
    job_id: str,
    session: Session = Depends(get_session),
    principal: Principal = Depends(current_principal),
    _: Settings = Depends(enabled),
) -> DocumentOut:
    return _out(_owned(session, principal, job_id))


@router.post("/{job_id}/approve", response_model=DocumentOut)
def approve(
    job_id: str,
    session: Session = Depends(get_session),
    principal: Principal = Depends(current_principal),
    _: Settings = Depends(enabled),
) -> DocumentOut:
    """The owner has reviewed the extracted text and asks for the explanation."""
    job = _owned(session, principal, job_id, lock=True)
    if job.status != "awaiting_review":
        raise DocumentError(409, "wrong_state", "This document is not waiting for review.")
    job.status, job.attempts, job.available_at, job.updated_at = (
        "explaining",
        0,
        jobs.now(),
        jobs.now(),
    )
    session.commit()
    return _out(job)


@router.post("/{job_id}/cancel", response_model=DocumentOut)
def cancel(
    job_id: str,
    session: Session = Depends(get_session),
    principal: Principal = Depends(current_principal),
    _: Settings = Depends(enabled),
    storage: LocalStorage = Depends(get_storage),
) -> DocumentOut:
    job = _owned(session, principal, job_id)
    if job.status in ("queued", "extracting", "awaiting_review", "explaining"):
        jobs.purge(session, storage, job.id, "cancelled", pending="cancellation_requested")
    session.expire_all()
    return _out(_owned(session, principal, job_id))


@router.delete("/{job_id}", status_code=204)
def delete_document(
    job_id: str,
    session: Session = Depends(get_session),
    principal: Principal = Depends(current_principal),
    _: Settings = Depends(enabled),
    storage: LocalStorage = Depends(get_storage),
) -> Response:
    job = _owned(session, principal, job_id)
    jobs.purge(session, storage, job.id, "deleted")
    return Response(status_code=204)

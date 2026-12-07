"""Durable document jobs on PostgreSQL.

- Claiming uses FOR UPDATE SKIP LOCKED and hands out a lease token with an expiry. A job
  whose lease expired (worker killed) is claimable again.
- Results are written with a conditional UPDATE on (id, lease_token, status). Deletion,
  cancellation or a newer lease clears or replaces the token, so a late, retried or
  duplicate worker's write matches no row and is dropped.
- Deletion revokes access at once (status leaves the readable set in the same commit),
  clears every content column, then removes the stored object. It is idempotent, and the
  sweep retries anything left in deletion_pending.
"""

import logging
import random
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import DocumentJob
from .explain import explain, sensitive_findings
from .extract import extract
from .storage import LocalStorage

log = logging.getLogger("openaid.documents")

LEASE_SECONDS = 120
MAX_ATTEMPTS = 3
ORPHAN_GRACE_SECONDS = 600
WORK_STATES = ("queued", "explaining")
ACTIVE_STATES = ("queued", "extracting", "awaiting_review", "explaining", "ready")
GONE_STATES = ("deletion_pending", "deleted", "expired", "cancelled")
_CLEAR = {"extracted": None, "review": None, "explanation": None, "sha256": None}


def now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class Claim:
    job_id: str
    token: str
    stage: str  # "extract" or "explain"
    kind: str
    object_key: str | None
    extracted: dict | None


def claim(session: Session, worker: str, at: datetime | None = None) -> Claim | None:
    at = at or now()
    job = session.execute(
        select(DocumentJob)
        .where(
            DocumentJob.status.in_(("queued", "extracting", "explaining")),
            DocumentJob.available_at <= at,
            (DocumentJob.lease_expires_at.is_(None)) | (DocumentJob.lease_expires_at < at),
        )
        .order_by(DocumentJob.available_at, DocumentJob.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    ).scalar_one_or_none()
    if job is None:
        session.rollback()
        return None
    # A job left in "extracting" by a dead worker is extracted again.
    stage = "explain" if job.status == "explaining" else "extract"
    token = secrets.token_hex(16)
    job.status = "explaining" if stage == "explain" else "extracting"
    job.lease_token, job.lease_owner = token, worker[:80]
    job.lease_expires_at = at + timedelta(seconds=LEASE_SECONDS)
    job.attempts += 1
    job.updated_at = at
    claimed = Claim(job.id, token, stage, job.kind, job.object_key, job.extracted)
    session.commit()
    return claimed


def _finish(session: Session, c: Claim, expected: str, **values) -> bool:
    """Write a result only if this worker still holds the lease; returns whether it did."""
    result = session.execute(
        update(DocumentJob)
        .where(
            DocumentJob.id == c.job_id,
            DocumentJob.lease_token == c.token,
            DocumentJob.status == expected,
        )
        .values(
            lease_token=None, lease_owner=None, lease_expires_at=None, updated_at=now(), **values
        )
    )
    session.commit()
    if result.rowcount == 0:  # type: ignore[attr-defined]
        log.info("document job %s: stale result dropped", c.job_id)
        return False
    return True


def _fail(session: Session, c: Claim, expected: str, code: str) -> bool:
    return _finish(session, c, expected, status="failed", error_code=code, **_CLEAR)


def run_claim(session: Session, storage: LocalStorage, settings: Settings, c: Claim) -> bool:
    """Do the work for one claim. Returns whether the result was saved."""
    if c.stage == "extract":
        if c.object_key is None:
            return _fail(session, c, "extracting", "source_missing")
        try:
            data = storage.read(c.object_key)
        except FileNotFoundError:
            return _fail(session, c, "extracting", "source_missing")
        result = extract(
            data,
            c.kind,
            max_pages=settings.documents_max_pages,
            timeout_seconds=settings.documents_parse_timeout_seconds,
            memory_mb=settings.documents_parse_memory_mb,
            ocr_languages=settings.documents_ocr_languages,
        )
        if not result.ok or not result.pages:
            return _fail(session, c, "extracting", result.code or "malformed_file")
        pages = result.pages
        return _finish(
            session,
            c,
            "extracting",
            status="awaiting_review",
            page_count=len(pages),
            extracted={"pages": pages},
            review={
                "sensitive": sensitive_findings(pages),
                "low_text_pages": [p["page"] for p in pages if p.get("low_text")],
            },
        )
    pages = (c.extracted or {}).get("pages", [])
    return _finish(session, c, "explaining", status="ready", explanation=explain(pages))


def release(session: Session, c: Claim, at: datetime | None = None) -> None:
    """Hand a job back after an unexpected error, with backoff; fail it after MAX_ATTEMPTS."""
    at = at or now()
    job = session.get(DocumentJob, c.job_id, with_for_update=True)
    if job is None or job.lease_token != c.token:
        session.rollback()
        return
    if job.attempts >= MAX_ATTEMPTS:
        job.status, job.error_code = "failed", "processing_error"
        for column, value in _CLEAR.items():
            setattr(job, column, value)
    else:
        job.status = "explaining" if c.stage == "explain" else "queued"
        delay = 5 * 2**job.attempts + random.uniform(0, 3)  # noqa: S311 - jitter, not security
        job.available_at = at + timedelta(seconds=delay)
    job.lease_token = job.lease_owner = job.lease_expires_at = None
    job.updated_at = at
    session.commit()


def work_once(session: Session, storage: LocalStorage, settings: Settings, worker: str) -> bool:
    c = claim(session, worker)
    if c is None:
        return False
    try:
        run_claim(session, storage, settings, c)
    except Exception:
        log.exception("document job %s failed", c.job_id)
        session.rollback()
        release(session, c)
    return True


def purge(
    session: Session,
    storage: LocalStorage,
    job_id: str,
    final: str,
    pending: str = "deletion_pending",
) -> None:
    """Revoke, clear content and remove the stored object. Safe to repeat.

    `pending` is the in-between state: deletion_pending for delete and expiry,
    cancellation_requested for cancel.
    """
    job = session.get(DocumentJob, job_id, with_for_update=True)
    if job is None or job.status in ("deleted", "expired", "cancelled"):
        session.rollback()
        return
    key = job.object_key
    job.status = pending
    job.lease_token = job.lease_owner = job.lease_expires_at = None
    for column, value in _CLEAR.items():
        setattr(job, column, value)
    job.updated_at = now()
    session.commit()  # access is revoked from here on
    if key:
        storage.delete(key)
    session.execute(
        update(DocumentJob)
        .where(DocumentJob.id == job_id, DocumentJob.status == pending)
        .values(status=final, object_key=None, deleted_at=now(), updated_at=now())
    )
    session.commit()


def sweep(session: Session, storage: LocalStorage, at: datetime | None = None) -> dict:
    """Expire old jobs, finish interrupted deletions and remove orphaned objects."""
    at = at or now()
    expired = (
        session.execute(
            select(DocumentJob.id).where(
                DocumentJob.expires_at <= at,
                DocumentJob.status.not_in(("deleted", "expired", "cancelled")),
            )
        )
        .scalars()
        .all()
    )
    for job_id in expired:
        purge(session, storage, job_id, "expired")
    pending = session.execute(
        select(DocumentJob.id, DocumentJob.status).where(
            DocumentJob.status.in_(("deletion_pending", "cancellation_requested"))
        )
    ).all()
    for job_id, status in pending:
        if status == "deletion_pending":
            purge(session, storage, job_id, "deleted")
        else:
            purge(session, storage, job_id, "cancelled", pending="cancellation_requested")
    referenced = set(
        session.execute(
            select(DocumentJob.object_key).where(DocumentJob.object_key.is_not(None))
        ).scalars()
    )
    orphans = [k for k in storage.keys_older_than(ORPHAN_GRACE_SECONDS) if k not in referenced]
    for key in orphans:
        storage.delete(key)
    session.commit()
    return {"expired": len(expired), "deletions_finished": len(pending), "orphans": len(orphans)}

"""Document explainer: upload defences (A14), deletion races (A15), durable jobs (A16)."""

import os
import shutil
import stat
import struct
import subprocess
import sys
import time
from datetime import timedelta
from io import BytesIO
from pathlib import Path

import pytest
from sqlalchemy import select

from openaid_api.config import ConfigError, Settings, get_settings
from openaid_api.documents import jobs
from openaid_api.documents.api import get_document_settings, notice_version
from openaid_api.documents.extract import _limits, ocr_engine
from openaid_api.documents.storage import LocalStorage
from openaid_api.models import DocumentJob

# The extraction sandbox relies on POSIX rlimits and file modes; on Windows it refuses to run.
posix_only = pytest.mark.skipif(sys.platform == "win32", reason="needs POSIX rlimits and modes")

LETTER = (
    "Notice of hearing\n"
    "Your hearing is scheduled for March 3, 2026 at 9:00 AM.\n"
    "You must bring your passport and this letter.\n"
    "Please submit the attached form no later than 03/04/2026.\n"
    "Reference A-123-456-789. Questions: call 312-555-0142.\n"
)


def make_pdf(pages: list[str]) -> bytes:
    """A minimal valid PDF with one line of Helvetica text per page."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", ""]
    kids = []
    font_id = 3
    objects.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for text in pages:
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET"
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
        content_id = len(objects)
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {content_id} 0 R >>"
        )
        kids.append(f"{len(objects)} 0 R")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(pages)} >>"
    out = BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(f"{i} 0 obj\n{body}\nendobj\n".encode())
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    out.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return out.getvalue()


def png_header(width: int, height: int) -> bytes:
    return (
        b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", width, height)
    )


@pytest.fixture
def doc_settings(tmp_path):
    return get_settings().model_copy(
        update={
            "documents_enabled": True,
            "documents_storage_dir": str(tmp_path / "docs"),
            "documents_max_bytes": 200_000,
            "documents_max_pages": 3,
            "documents_max_pixels": 4_000_000,
            "documents_daily_per_user": 5,
            "documents_parse_timeout_seconds": 20,
        }
    )


@pytest.fixture
def docs(client, doc_settings, make_token):
    from openaid_api.main import app

    app.dependency_overrides[get_document_settings] = lambda: doc_settings

    class Docs:
        storage = LocalStorage(doc_settings.documents_storage_dir)

        def headers(self, sub="doc-owner", ctype="text/plain"):
            return {"Authorization": f"Bearer {make_token(sub=sub)}", "Content-Type": ctype}

        def upload(self, data: bytes, ctype="text/plain", sub="doc-owner", consent=None):
            return client.post(
                "/v1/documents",
                params={"consent_version": consent or notice_version(doc_settings)},
                content=data,
                headers=self.headers(sub, ctype),
            )

        def get(self, job_id, sub="doc-owner"):
            return client.get(f"/v1/documents/{job_id}", headers=self.headers(sub))

    return Docs()


def work(db, settings) -> None:
    storage = LocalStorage(settings.documents_storage_dir)
    while jobs.work_once(db, storage, settings, "test-worker"):
        pass


# --- A14: upload defences ---------------------------------------------------------------


def test_documents_are_off_unless_enabled(client, make_token):
    assert client.get("/v1/capabilities").json()["documents"] is False
    r = client.post(
        "/v1/documents",
        params={"consent_version": notice_version(get_settings())},
        content=b"hello there",
        headers={"Authorization": f"Bearer {make_token()}", "Content-Type": "text/plain"},
    )
    assert r.status_code == 503 and r.json()["code"] == "documents_unavailable"


def test_production_refuses_to_enable_documents():
    base = {
        "mode": "production",
        "visible_datasets": ["real"],
        "cors_origins": ["https://openaid.example"],
        "rate_limit_salt": "x" * 20,
        "database_url": "postgresql+psycopg://u:p@db.internal/openaid",
    }
    Settings(**base).validate_for_mode()
    with pytest.raises(ConfigError, match="D-025"):
        Settings(**base, documents_enabled=True).validate_for_mode()


def test_upload_needs_sign_in_and_current_consent(client, docs, doc_settings):
    r = client.post(
        "/v1/documents",
        params={"consent_version": notice_version(get_settings())},
        content=b"hi there",
    )
    assert r.status_code == 401
    assert docs.upload(LETTER.encode(), consent="2020-01-01").json()["code"] == "consent_required"
    notice = client.get("/v1/documents/notice").json()
    assert (
        notice["notice_version"] == notice_version(doc_settings)
        and notice["external_providers"] == []
    )


@pytest.mark.parametrize(
    ("data", "ctype", "status", "code"),
    [
        (png_header(10, 10) + b"\x00" * 20, "application/pdf", 415, "type_mismatch"),
        (b"%PDF-1.4\n%fake", "image/png", 415, "type_mismatch"),
        (b"<!DOCTYPE html><script>alert(1)</script>", "text/plain", 415, "unsupported_type"),
        (b"<svg onload=alert(1)></svg>", "text/plain", 415, "unsupported_type"),
        (b"PK\x03\x04rest-of-zip", "application/pdf", 415, "unsupported_type"),
        (b"MZ\x90\x00", "application/octet-stream", 415, "unsupported_type"),
        (b"hello", "application/zip", 415, "unsupported_type"),
        (b"\xff\xfe\x00b\x00a\x00d", "text/plain", 415, "unsupported_type"),
        (png_header(100_000, 100_000), "image/png", 413, "image_too_large"),
        (b"x" * 200_001, "text/plain", 413, "file_too_large"),
        (b"", "text/plain", 422, "empty_file"),
    ],
    # Named ids: a 200 KB parameter in PYTEST_CURRENT_TEST exceeds Windows' env var limit.
    ids=[
        "png-as-pdf",
        "pdf-as-png",
        "html",
        "svg",
        "zip-as-pdf",
        "exe",
        "zip-type",
        "utf16-text",
        "huge-image",
        "oversize-text",
        "empty",
    ],
)
def test_upload_rejects_spoofed_oversize_and_active_files(docs, data, ctype, status, code):
    r = docs.upload(data, ctype)
    assert (r.status_code, r.json()["code"]) == (status, code)
    assert docs.storage.keys_older_than(-1) == []  # nothing was stored


@pytest.mark.parametrize(
    ("data", "ctype", "code"),
    [
        (b"%PDF-1.4\nthis is not really a pdf", "application/pdf", "malformed_file"),
        (make_pdf(["one", "two", "three", "four"]), "application/pdf", "too_many_pages"),
    ],
    ids=["malformed-pdf", "too-many-pages"],
)
@posix_only
def test_parser_level_failures_are_reported_not_hidden(db, docs, doc_settings, data, ctype, code):
    job = docs.upload(data, ctype).json()
    work(db, doc_settings)
    got = docs.get(job["id"]).json()
    assert (got["status"], got["error_code"]) == ("failed", code)
    assert got["pages"] is None and got["explanation"] is None


# --- OCR (D-031) ---------------------------------------------------------------------------

OCR_LETTER = (Path(__file__).parent / "fixtures" / "ocr_letter.png").read_bytes()
needs_tesseract = pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract missing")


def test_images_fail_clearly_when_ocr_is_off(db, docs, doc_settings):
    off = doc_settings.model_copy(update={"documents_ocr_languages": None})
    job = docs.upload(OCR_LETTER, "image/png").json()
    work(db, off)
    got = docs.get(job["id"]).json()
    assert (got["status"], got["error_code"]) == ("failed", "ocr_unavailable")


def test_ocr_language_setting_cannot_carry_arguments():
    assert ocr_engine("eng; rm -rf /") is None
    assert ocr_engine("eng --user-words /etc/passwd") is None
    assert ocr_engine("") is None


@posix_only
@needs_tesseract
def test_ocr_reads_an_image_inside_the_sandbox(db, docs, doc_settings):
    job = docs.upload(OCR_LETTER, "image/png").json()
    work(db, doc_settings)
    got = docs.get(job["id"]).json()
    assert got["status"] == "awaiting_review", got
    page = got["pages"][0]
    assert page["ocr"] is True and "hearing" in page["text"].lower()
    assert "March 3, 2026" in page["text"]


@posix_only
@needs_tesseract
def test_ocr_notice_is_a_separate_consent(client, docs, doc_settings):
    notice = client.get("/v1/documents/notice").json()
    assert notice["notice_version"].endswith("-ocr")
    assert any("text recognition" in line for line in notice["processed"])
    # Consent given to the notice without OCR does not cover reading images.
    assert docs.upload(LETTER.encode(), consent="2026-09-29").json()["code"] == "consent_required"


@posix_only
@needs_tesseract
def test_a_corrupt_image_is_reported_not_hidden(db, docs, doc_settings):
    job = docs.upload(png_header(800, 600) + bytes(64), "image/png").json()
    work(db, doc_settings)
    got = docs.get(job["id"]).json()
    assert got["status"] == "failed" and got["pages"] is None


@posix_only
def test_encrypted_pdf_is_rejected(db, docs, doc_settings):
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt("secret")
    buf = BytesIO()
    writer.write(buf)
    job = docs.upload(buf.getvalue(), "application/pdf").json()
    work(db, doc_settings)
    assert docs.get(job["id"]).json()["error_code"] == "encrypted_file"


def test_other_users_cannot_see_or_delete_a_document(client, docs):
    job = docs.upload(LETTER.encode()).json()
    other = docs.headers(sub="someone-else")
    assert client.get(f"/v1/documents/{job['id']}", headers=other).status_code == 404
    assert client.delete(f"/v1/documents/{job['id']}", headers=other).status_code == 404
    assert client.get("/v1/documents", headers=other).json() == []
    assert docs.get(job["id"]).status_code == 200


@posix_only
def test_stored_files_are_private_and_randomly_named(db, docs):
    job = docs.upload(LETTER.encode()).json()
    row = db.get(DocumentJob, job["id"])
    path = docs.storage.root / row.object_key
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(docs.storage.root.stat().st_mode) == 0o700
    assert len(row.object_key) == 32 and "letter" not in row.object_key


@posix_only
def test_sandbox_cannot_write_files(tmp_path):
    target = tmp_path / "written.txt"
    proc = subprocess.run(
        [sys.executable, "-c", f"f = open({str(target)!r}, 'w'); f.write('x' * 10); f.flush()"],
        preexec_fn=_limits(5, 512),
        capture_output=True,
        env={},
        check=False,
    )
    # Python ignores SIGXFSZ, so the write raises (File too large) instead of killing.
    assert proc.returncode != 0 and b"File too large" in proc.stderr
    assert not target.exists() or target.stat().st_size == 0


# --- happy path: review, then literal facts -----------------------------------------------


@posix_only
def test_text_document_is_reviewed_then_explained_with_page_references(
    db, client, docs, doc_settings
):
    job = docs.upload(LETTER.encode()).json()
    assert job["status"] == "queued"
    work(db, doc_settings)
    got = docs.get(job["id"]).json()
    assert got["status"] == "awaiting_review"
    assert "March 3, 2026" in got["pages"][0]["text"]
    kinds = {f["type"] for f in got["review"]["sensitive"]}
    assert {"a_number", "phone"} <= kinds

    r = client.post(f"/v1/documents/{job['id']}/approve", headers=docs.headers())
    assert r.json()["status"] == "explaining"
    work(db, doc_settings)
    ex = docs.get(job["id"]).json()["explanation"]
    assert ex["method"] == "local-rules" and ex["interpretation"] is None
    dates = {d["text"]: d for d in ex["dates"]}
    assert dates["March 3, 2026"]["page"] == 1 and not dates["March 3, 2026"]["ambiguous"]
    assert dates["03/04/2026"]["ambiguous"]  # March 4 or April 3: never resolved
    assert any("passport" in r["excerpt"] for r in ex["requests"])
    joined = " ".join(d["excerpt"] for d in ex["dates"]) + " ".join(
        r["excerpt"] for r in ex["requests"]
    )
    assert "123-456-789" not in joined and "555-0142" not in joined  # masked in output
    assert ex["questions"]


@posix_only
def test_pdf_text_keeps_page_numbers(db, client, docs, doc_settings):
    job = docs.upload(
        make_pdf(["Hearing on April 7, 2026.", "You must bring your ID card."]), "application/pdf"
    ).json()
    work(db, doc_settings)
    got = docs.get(job["id"]).json()
    assert [p["page"] for p in got["pages"]] == [1, 2]
    client.post(f"/v1/documents/{job['id']}/approve", headers=docs.headers())
    work(db, doc_settings)
    ex = docs.get(job["id"]).json()["explanation"]
    assert ex["dates"][0]["page"] == 1 and ex["requests"][0]["page"] == 2


def test_repeated_upload_reuses_the_job_and_quota_is_enforced(docs):
    first = docs.upload(LETTER.encode()).json()
    assert docs.upload(LETTER.encode()).json()["id"] == first["id"]
    for i in range(4):
        assert docs.upload(f"document number {i} text".encode()).status_code == 201
    r = docs.upload(b"one too many documents")
    assert (r.status_code, r.json()["code"]) == (429, "quota_reached")


# --- A15: deletion and cancellation races ---------------------------------------------------


def test_delete_during_extraction_revokes_access_and_drops_late_output(
    db, client, docs, doc_settings
):
    job = docs.upload(LETTER.encode()).json()
    key = db.get(DocumentJob, job["id"]).object_key
    claim = jobs.claim(db, "slow-worker")
    assert claim and claim.job_id == job["id"]

    assert client.delete(f"/v1/documents/{job['id']}", headers=docs.headers()).status_code == 204
    gone = docs.get(job["id"]).json()
    assert gone["status"] == "deleted" and gone["pages"] is None and gone["deleted_at"]
    assert not docs.storage.exists(key)

    # The worker finishes afterwards: nothing is written back.
    assert jobs.run_claim(db, docs.storage, doc_settings, claim) is False
    db.expire_all()
    row = db.get(DocumentJob, job["id"])
    assert (row.status, row.extracted, row.review, row.explanation) == ("deleted", None, None, None)
    # Deleting again is fine.
    assert client.delete(f"/v1/documents/{job['id']}", headers=docs.headers()).status_code == 204


@posix_only
def test_cancel_during_explanation_prevents_output(db, client, docs, doc_settings):
    job = docs.upload(LETTER.encode()).json()
    work(db, doc_settings)
    client.post(f"/v1/documents/{job['id']}/approve", headers=docs.headers())
    claim = jobs.claim(db, "slow-worker")
    assert claim and claim.stage == "explain"
    r = client.post(f"/v1/documents/{job['id']}/cancel", headers=docs.headers())
    assert r.json()["status"] == "cancelled" and r.json()["pages"] is None
    assert jobs.run_claim(db, docs.storage, doc_settings, claim) is False
    db.expire_all()
    assert db.get(DocumentJob, job["id"]).explanation is None


# --- A16: durable jobs -------------------------------------------------------------------------


@posix_only
def test_expired_lease_is_recovered_and_the_stale_worker_cannot_write(db, docs, doc_settings):
    job = docs.upload(LETTER.encode()).json()
    t0 = jobs.now()
    dead = jobs.claim(db, "worker-a", at=t0)
    assert jobs.claim(db, "worker-b", at=t0 + timedelta(seconds=10)) is None  # lease held
    later = t0 + timedelta(seconds=jobs.LEASE_SECONDS + 1)
    fresh = jobs.claim(db, "worker-b", at=later)
    assert fresh and fresh.job_id == job["id"] and fresh.token != dead.token

    assert jobs.run_claim(db, docs.storage, doc_settings, fresh) is True
    assert jobs.run_claim(db, docs.storage, doc_settings, dead) is False  # duplicate delivery
    db.expire_all()
    row = db.get(DocumentJob, job["id"])
    assert row.status == "awaiting_review" and row.attempts == 2
    assert len(row.extracted["pages"]) == 1


def test_errors_retry_with_backoff_then_fail(db, docs, doc_settings, monkeypatch):
    job = docs.upload(LETTER.encode()).json()

    def boom(*args, **kwargs):
        raise RuntimeError("worker crashed")

    monkeypatch.setattr(jobs, "run_claim", boom)
    at = jobs.now()
    for attempt in range(1, jobs.MAX_ATTEMPTS + 1):
        c = jobs.claim(db, "w", at=at)
        assert c is not None
        jobs.release(db, c, at=at)
        db.expire_all()
        row = db.get(DocumentJob, job["id"])
        if attempt < jobs.MAX_ATTEMPTS:
            assert row.status == "queued" and row.available_at > at
            at = row.available_at
    assert (row.status, row.error_code) == ("failed", "processing_error")
    assert jobs.claim(db, "w", at=at + timedelta(hours=1)) is None


def test_sweep_expires_documents_and_removes_orphans(db, docs, doc_settings):
    job = docs.upload(LETTER.encode()).json()
    key = db.get(DocumentJob, job["id"]).object_key
    orphan = docs.storage.put(b"left behind by a crash")
    old = time.time() - jobs.ORPHAN_GRACE_SECONDS - 5
    os.utime(docs.storage.root / orphan, (old, old))
    fresh_orphan = docs.storage.put(b"upload still in flight")

    report = jobs.sweep(db, docs.storage, at=jobs.now() + timedelta(hours=25))
    assert report == {"expired": 1, "deletions_finished": 0, "orphans": 1}
    assert docs.get(job["id"]).json()["status"] == "expired"
    assert not docs.storage.exists(key) and not docs.storage.exists(orphan)
    assert docs.storage.exists(fresh_orphan)
    assert db.execute(select(DocumentJob.object_key)).scalars().all() == [None]

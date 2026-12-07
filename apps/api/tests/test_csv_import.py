import csv
import io

import pytest
from sqlalchemy import select

from openaid_api.importer import CSV_COLUMNS, csv_to_payload, import_payload
from openaid_api.models import Service


def _csv(rows: list[dict[str, str]]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_COLUMNS)
    w.writeheader()
    for r in rows:
        w.writerow(r)
    return buf.getvalue()


BASE = {
    "org_external_id": "csv-org",
    "org_name": "CSV Test Org (demo)",
    "description": "A synthetic service imported from CSV.",
    "categories": "legal|employment",
    "areas": "IL-cook|IL-will",
    "languages": "es|en",
    "publication_state": "published",
    "source_url": "https://example.org/csv-source",
    "source_publisher": "Synthetic CSV source",
    "source_excerpt": "Synthetic excerpt.",
}


def test_csv_rows_import_like_json(db):
    text = _csv(
        [
            {**BASE, "external_id": "csv-1", "slug": "csv-one", "name": "CSV service one"},
            {
                **BASE,
                "external_id": "csv-2",
                "slug": "csv-two",
                "name": "CSV service two",
                "fee_status": "free",
            },
            {
                **BASE,
                "external_id": "csv-3",
                "slug": "Bad Slug",
                "name": "Broken",
                "fee_status": "cheap",
            },
        ]
    )
    report = import_payload(db, csv_to_payload(text, "demo"), dry_run=False)
    assert [r.outcome for r in report.rows] == ["created", "created", "invalid"]
    assert report.rows[2].row == 3
    assert "slug" in report.error_csv() and "fee_status" in report.error_csv()

    one = db.execute(select(Service).where(Service.slug == "csv-one")).scalar_one()
    assert one.fee_status == "unknown"  # empty cell stays unknown
    assert one.what_to_bring is None
    assert sorted(a.code for a in one.areas) == ["IL-cook", "IL-will"]
    assert one.sources[0].source.canonical_url == "https://example.org/csv-source"

    again = import_payload(db, csv_to_payload(text, "demo"), dry_run=True)
    assert [r.outcome for r in again.rows] == ["unchanged", "unchanged", "invalid"]


def test_csv_rejects_unknown_columns():
    with pytest.raises(ValueError, match="unknown columns"):
        csv_to_payload("external_id,slug,org_external_id,org_name,name,ssn\n", "demo")

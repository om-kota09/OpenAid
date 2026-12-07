import copy
import json

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from openaid_api.config import ConfigError, Mode, Settings
from openaid_api.importer import import_payload
from openaid_api.models import ReviewEvent, Service
from tests.conftest import FIXTURE


def _payload():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_reimport_is_idempotent(db):
    report = import_payload(db, _payload(), dry_run=True)
    assert report.summary() == {"unchanged": 24}


def test_update_keeps_unchanged_areas_and_languages(db):
    payload = _payload()
    payload["services"][0]["description"] += " Updated."
    report = import_payload(db, payload, dry_run=True)
    assert report.summary() == {"updated": 1, "unchanged": 23}


def test_real_dataset_is_valid(db):
    payload = json.loads((FIXTURE.parents[1] / "real" / "chicagoland.json").read_text("utf-8"))
    assert payload["dataset"] == "real"
    report = import_payload(db, payload, dry_run=True)
    assert set(report.summary()) == {"created"}, report.error_csv()
    for svc in payload["services"]:
        # Every published real record cites a source with a verbatim excerpt (D-029).
        assert svc["sources"] and all(s.get("excerpt") for s in svc["sources"])
        assert svc["source_retrieved_at"] and svc["review_state"] == "source_checked"


def test_row_level_validation_and_error_report(db):
    payload = _payload()
    bad = copy.deepcopy(payload["services"][0])
    bad.update(external_id="demo-bad", slug="Not A Slug", fee_status="cheap")
    payload["services"] = [bad]
    report = import_payload(db, payload, dry_run=True)
    assert report.rows[0].outcome == "invalid"
    csv = report.error_csv()
    assert "slug" in csv and "fee_status" in csv


def test_office_points_outside_illinois_are_rejected(db):
    payload = _payload()
    bad = copy.deepcopy(payload["services"][0])
    # Latitude and longitude swapped: a typical geocoding slip.
    bad["locations"][0].update(latitude=-88.29, longitude=41.76)
    payload["services"] = [bad]
    report = import_payload(db, payload, dry_run=True)
    assert report.rows[0].outcome == "invalid"
    assert "latitude" in report.error_csv()


def test_import_cannot_mint_human_review(db):
    payload = _payload()
    row = copy.deepcopy(payload["services"][0])
    row.update(external_id="demo-new", slug="demo-new", review_state="human_reviewed")
    payload["services"] = [row]
    report = import_payload(db, payload, dry_run=True)
    assert report.rows[0].outcome == "invalid"


def test_database_rejects_system_human_review(db):
    svc = db.execute(select(Service).limit(1)).scalar_one()
    db.add(ReviewEvent(service_id=svc.id, kind="human_reviewed", actor="bot", actor_type="system"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_human_reviewed_record_is_not_overwritten(db):
    svc = db.execute(
        select(Service).where(Service.slug == "riverbend-immigration-consultations")
    ).scalar_one()
    svc.review_state = "human_reviewed"
    svc.human_reviewed_at = svc.source_checked_at
    db.flush()
    payload = _payload()
    row = next(s for s in payload["services"] if s["slug"] == svc.slug)
    row["phone"] = "(312) 555-0199"
    payload["services"] = [row]
    report = import_payload(db, payload, dry_run=True)
    assert report.rows[0].outcome == "needs_editor_review"


def test_real_dataset_requires_sources(db):
    payload = _payload()
    payload["dataset"] = "real"
    row = copy.deepcopy(payload["services"][0])
    row.update(external_id="real-x", slug="real-x", sources=[])
    payload["services"] = [row]
    payload["organizations"] = payload["organizations"][:1]
    report = import_payload(db, payload, dry_run=True)
    assert report.rows[0].outcome == "invalid"


@pytest.mark.parametrize(
    "overrides",
    [
        {"visible_datasets": ["demo"]},
        {"visible_datasets": ["real"], "cors_origins": ["*"]},
        {"visible_datasets": ["real"], "cors_origins": ["https://x.example"]},  # localhost db
    ],
)
def test_a18_production_guard(overrides):
    settings = Settings(mode=Mode.production, **overrides)
    with pytest.raises(ConfigError):
        settings.validate_for_mode()


def test_production_guard_accepts_safe_config():
    Settings(
        mode=Mode.production,
        visible_datasets=["real"],
        cors_origins=["https://openaid.example"],
        database_url="postgresql+psycopg://u@db.internal/openaid",
        rate_limit_salt="a-unique-production-salt",
    ).validate_for_mode()

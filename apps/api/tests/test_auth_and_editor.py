import time

import pytest
from sqlalchemy import select

from openaid_api.models import AdminAuditEvent, AppProfile, ReviewEvent, Service
from tests.conftest import search, slugs


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _make_editor(db, sub: str = "editor-1") -> None:
    db.add(AppProfile(auth_subject=sub, role="editor"))
    db.flush()


def _service(db, slug: str) -> Service:
    return db.execute(select(Service).where(Service.slug == slug)).scalar_one()


# --- A08: the real validation boundary ------------------------------------------------


def test_a08_missing_token(client):
    r = client.get("/v1/admin/me")
    assert r.status_code == 401 and r.json()["code"] == "not_signed_in"
    assert r.headers["WWW-Authenticate"] == "Bearer"


def test_a08_valid_member_lacks_editor_role(client, make_token):
    r = client.get("/v1/admin/me", headers=_auth(make_token("member-1")))
    assert r.status_code == 403 and r.json()["code"] == "forbidden"


def test_a08_role_claims_in_token_are_ignored(client, make_token):
    token = make_token("member-2", role="admin", app_metadata={"role": "editor"})
    assert client.get("/v1/admin/me", headers=_auth(token)).status_code == 403


def test_a08_valid_editor(client, db, make_token):
    _make_editor(db)
    r = client.get("/v1/admin/me", headers=_auth(make_token("editor-1")))
    assert r.status_code == 200 and r.json() == {"subject": "editor-1", "role": "editor"}


def test_a08_expired(client, db, make_token):
    _make_editor(db)
    token = make_token("editor-1", exp=int(time.time()) - 120)
    r = client.get("/v1/admin/me", headers=_auth(token))
    assert r.status_code == 401 and r.json()["code"] == "session_expired"


def test_a08_tampered_signature(client, db, make_token):
    from cryptography.hazmat.primitives.asymmetric import ec

    _make_editor(db)
    forged = make_token("editor-1", key=ec.generate_private_key(ec.SECP256R1()))
    assert client.get("/v1/admin/me", headers=_auth(forged)).status_code == 401
    good = make_token("editor-1")
    head, body, sig = good.split(".")
    tampered = ".".join([head, body[:-2] + ("AA" if body[-2:] != "AA" else "BB"), sig])
    assert client.get("/v1/admin/me", headers=_auth(tampered)).status_code == 401


def test_a08_wrong_audience_and_issuer(client, db, make_token):
    _make_editor(db)
    assert (
        client.get("/v1/admin/me", headers=_auth(make_token("editor-1", aud="other"))).status_code
        == 401
    )
    assert (
        client.get(
            "/v1/admin/me", headers=_auth(make_token("editor-1", iss="https://evil"))
        ).status_code
        == 401
    )


def test_a08_missing_expiry_and_symmetric_alg_rejected(client, db, make_token):
    import jwt

    _make_editor(db)
    assert (
        client.get("/v1/admin/me", headers=_auth(make_token("editor-1", exp=None))).status_code
        == 401
    )
    hs = jwt.encode(
        {
            "sub": "editor-1",
            "iss": "https://auth.test/auth/v1",
            "aud": "authenticated",
            "iat": int(time.time()),
            "exp": int(time.time()) + 60,
        },
        "a-shared-secret-that-is-long-enough-for-hs256",
        algorithm="HS256",
    )
    assert client.get("/v1/admin/me", headers=_auth(hs)).status_code == 401


# --- A09: editorial conflict -------------------------------------------------------


def test_a09_concurrent_edits_conflict(client, db, make_token):
    _make_editor(db, "editor-1")
    _make_editor(db, "editor-2")
    svc = _service(db, "cedar-employment-coaching")
    v = svc.version
    first = client.patch(
        f"/v1/admin/services/{svc.id}",
        json={"expected_version": v, "changes": {"phone": "(312) 555-0177"}},
        headers=_auth(make_token("editor-1")),
    )
    assert first.status_code == 200 and first.json()["version"] == v + 1
    second = client.patch(
        f"/v1/admin/services/{svc.id}",
        json={"expected_version": v, "changes": {"phone": "(312) 555-0188"}},
        headers=_auth(make_token("editor-2")),
    )
    assert second.status_code == 409
    assert second.json()["code"] == "version_conflict"
    assert second.json()["details"]["current_version"] == v + 1
    detail = client.get(
        f"/v1/admin/services/{svc.id}", headers=_auth(make_token("editor-1"))
    ).json()
    assert detail["fields"]["phone"] == "(312) 555-0177"
    assert (
        detail["review_state"] == "needs_recheck"
    )  # edited content is no longer the checked content


def test_edit_changes_coverage_and_search(client, db, make_token):
    _make_editor(db)
    svc = _service(db, "cedar-employment-coaching")
    r = client.patch(
        f"/v1/admin/services/{svc.id}",
        json={"expected_version": svc.version, "changes": {"areas": ["IL-will"]}},
        headers=_auth(make_token("editor-1")),
    )
    assert r.status_code == 200
    assert "cedar-employment-coaching" not in slugs(
        search(client, area="IL-kane", categories=["employment"])
    )
    assert "cedar-employment-coaching" in slugs(
        search(client, area="IL-will", categories=["employment"])
    )


def test_invalid_edit_is_rejected(client, db, make_token):
    _make_editor(db)
    svc = _service(db, "cedar-employment-coaching")
    r = client.patch(
        f"/v1/admin/services/{svc.id}",
        json={
            "expected_version": svc.version,
            "changes": {"areas": ["Kane"], "fee_status": "cheap"},
        },
        headers=_auth(make_token("editor-1")),
    )
    assert r.status_code == 422


@pytest.mark.parametrize(
    "field",
    ["name", "description", "categories", "delivery_modes", "fee_status", "areas", "languages"],
)
def test_clearing_a_required_field_is_rejected(client, db, make_token, field):
    _make_editor(db)
    svc = _service(db, "cedar-employment-coaching")
    r = client.patch(
        f"/v1/admin/services/{svc.id}",
        json={"expected_version": svc.version, "changes": {field: None}},
        headers=_auth(make_token("editor-1")),
    )
    assert r.status_code == 422


# --- A10 (directory part): withdrawal ------------------------------------------------


def test_a10_withdrawn_service_leaves_directory(client, db, make_token):
    _make_editor(db)
    svc = _service(db, "brightwater-esl")
    r = client.post(
        f"/v1/admin/services/{svc.id}/publication",
        json={"expected_version": svc.version, "state": "archived", "note": "Program closed"},
        headers=_auth(make_token("editor-1")),
    )
    assert r.status_code == 200
    assert "brightwater-esl" not in slugs(search(client, page_size=50))
    assert client.get("/v1/resources/brightwater-esl").status_code == 404


# --- A19: human review events come only from people ------------------------------------


def test_a19_editor_review_records_human_event_and_audit(client, db, make_token):
    _make_editor(db)
    svc = _service(db, "summit-career-services")
    r = client.post(
        f"/v1/admin/services/{svc.id}/review",
        json={"expected_version": svc.version, "note": "Called provider"},
        headers=_auth(make_token("editor-1")),
    )
    assert r.status_code == 200 and r.json()["review_state"] == "human_reviewed"
    event = db.execute(
        select(ReviewEvent).where(
            ReviewEvent.service_id == svc.id, ReviewEvent.kind == "human_reviewed"
        )
    ).scalar_one()
    assert event.actor == "editor-1" and event.actor_type == "human"
    audit = (
        db.execute(select(AdminAuditEvent).where(AdminAuditEvent.target_id == str(svc.id)))
        .scalars()
        .all()
    )
    assert [a.action for a in audit] == ["service.review"]
    detail = client.get("/v1/resources/summit-career-services").json()
    assert detail["human_reviewed_at"] is not None


def test_import_does_not_overwrite_editor_changes(client, db, make_token):
    import json

    from openaid_api.importer import import_payload
    from tests.conftest import FIXTURE

    _make_editor(db)
    svc = _service(db, "cedar-employment-coaching")
    client.patch(
        f"/v1/admin/services/{svc.id}",
        json={"expected_version": svc.version, "changes": {"phone": "(312) 555-0166"}},
        headers=_auth(make_token("editor-1")),
    )
    payload = json.loads(FIXTURE.read_text())
    payload["services"] = [
        s for s in payload["services"] if s["slug"] == "cedar-employment-coaching"
    ]
    report = import_payload(db, payload, dry_run=True)
    assert report.rows[0].outcome == "needs_editor_review"


# --- Corrections triage ---------------------------------------------------------------


def test_corrections_flow(client, db, make_token):
    _make_editor(db)
    url = "/v1/resources/lantern-english-classes/corrections"
    assert (
        client.post(
            url, json={"field": "hours", "message": "Classes moved to Tuesdays."}
        ).status_code
        == 201
    )
    headers = _auth(make_token("editor-1"))
    queue = client.get("/v1/admin/corrections", headers=headers).json()
    item = next(c for c in queue if c["service_slug"] == "lantern-english-classes")
    services = client.get("/v1/admin/services", headers=headers).json()
    assert services[0]["slug"] == "lantern-english-classes"  # open corrections sort first
    r = client.post(
        f"/v1/admin/corrections/{item['id']}", json={"status": "resolved"}, headers=headers
    )
    assert r.status_code == 200 and r.json()["status"] == "resolved"
    member = _auth(make_token("member-9"))
    assert client.get("/v1/admin/corrections", headers=member).status_code == 403


def test_accounts_capability_reflects_backend_config(client):
    assert client.get("/v1/capabilities").json()["accounts"] is True


def test_a_blank_correction_is_rejected(client):
    url = "/v1/resources/lantern-english-classes/corrections"
    assert client.post(url, json={"field": "hours", "message": "        "}).status_code == 422

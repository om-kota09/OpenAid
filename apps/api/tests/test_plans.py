"""Member plans: saving, steps, notes, merge (A06), isolation (A07), export and deletion."""

from sqlalchemy import select, update

from openaid_api.models import AppProfile, MemberPlanItem, Service

SLUG = "riverbend-immigration-consultations"
OTHER = "lantern-english-classes"


def _h(make_token, sub="member-a") -> dict:
    return {"Authorization": f"Bearer {make_token(sub=sub)}"}


def _plan(client, headers) -> list[dict]:
    r = client.get("/v1/me/plan", headers=headers)
    assert r.status_code == 200, r.text
    return r.json()["items"]


def test_plans_need_sign_in(client):
    assert client.get("/v1/me/plan").status_code == 401
    assert client.put(f"/v1/me/plan/items/{SLUG}").status_code == 401


def test_saving_is_idempotent_and_builds_provider_steps(client, make_token):
    h = _h(make_token)
    first = client.put(f"/v1/me/plan/items/{SLUG}", headers=h)
    assert first.status_code == 201
    again = client.put(f"/v1/me/plan/items/{SLUG}", headers=h)
    assert again.status_code == 200
    items = again.json()["items"]
    assert [i["slug"] for i in items] == [SLUG]
    kinds = [s["kind"] for s in items[0]["steps"]]
    assert kinds[0] == "requirement" and "contact" in kinds and kinds[-1] == "suggestion"
    assert items[0]["status"] == "current"


def test_only_published_visible_services_can_be_saved(client, make_token):
    h = _h(make_token)
    for slug in ("harbor-draft-program", "willow-closed-program", "no-such-service"):
        assert client.put(f"/v1/me/plan/items/{slug}", headers=h).status_code == 404


def test_notes_steps_and_order(client, make_token):
    h = _h(make_token)
    client.put(f"/v1/me/plan/items/{SLUG}", headers=h)
    client.put(f"/v1/me/plan/items/{OTHER}", headers=h)
    r = client.patch(f"/v1/me/plan/items/{SLUG}", headers=h, json={"note": "  Call on Tuesday  "})
    assert r.json()["items"][0]["note"] == "Call on Tuesday"
    r = client.patch(f"/v1/me/plan/items/{OTHER}", headers=h, json={"position": 0})
    assert [i["slug"] for i in r.json()["items"]] == [OTHER, SLUG]

    r = client.post(f"/v1/me/plan/items/{SLUG}/steps", headers=h, json={"text": "Bring my lease"})
    item = next(i for i in r.json()["items"] if i["slug"] == SLUG)
    custom = next(s for s in item["steps"] if s["kind"] == "custom")
    provider = next(s for s in item["steps"] if s["kind"] == "contact")

    assert (
        client.patch(
            f"/v1/me/plan/steps/{custom['id']}", headers=h, json={"done": True}
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/v1/me/plan/steps/{custom['id']}", headers=h, json={"text": "Bring lease and ID"}
        ).status_code
        == 200
    )
    # Provider text is never rewritten by the member; ticking it off is fine.
    assert (
        client.patch(
            f"/v1/me/plan/steps/{provider['id']}", headers=h, json={"text": "x"}
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/v1/me/plan/steps/{provider['id']}", headers=h, json={"done": True}
        ).status_code
        == 200
    )
    assert client.delete(f"/v1/me/plan/steps/{provider['id']}", headers=h).status_code == 422
    assert client.delete(f"/v1/me/plan/steps/{custom['id']}", headers=h).status_code == 204

    assert client.delete(f"/v1/me/plan/items/{OTHER}", headers=h).status_code == 204
    assert [i["slug"] for i in _plan(client, h)] == [SLUG]


def test_a07_members_cannot_reach_each_others_plans(client, make_token):
    a, b = _h(make_token, "member-a"), _h(make_token, "member-b")
    r = client.put(f"/v1/me/plan/items/{SLUG}", headers=a)
    client.patch(f"/v1/me/plan/items/{SLUG}", headers=a, json={"note": "private"})
    step_id = r.json()["items"][0]["steps"][0]["id"]

    assert _plan(client, b) == []
    # Guessing another member's step ID looks exactly like a step that does not exist.
    assert (
        client.patch(f"/v1/me/plan/steps/{step_id}", headers=b, json={"done": True}).status_code
        == 404
    )
    assert client.delete(f"/v1/me/plan/steps/{step_id}", headers=b).status_code == 404
    assert (
        client.patch(f"/v1/me/plan/items/{SLUG}", headers=b, json={"note": "x"}).status_code == 404
    )
    assert client.delete(f"/v1/me/plan/items/{SLUG}", headers=b).status_code == 404
    export_b = client.get("/v1/me/export", headers=b).json()
    assert export_b["plan"] == [] and "private" not in str(export_b)
    client.delete("/v1/me/data", headers=b)

    mine = _plan(client, a)
    assert mine[0]["note"] == "private" and not any(s["done"] for s in mine[0]["steps"])


def _guest_item(client, slug: str, done_kinds=("contact",)) -> dict:
    detail = client.get(f"/v1/resources/{slug}").json()
    steps = [
        {"kind": "contact", "text": detail.get("phone"), "done": "contact" in done_kinds},
        {"kind": "suggestion", "text": None, "done": False},
    ]
    return {"slug": slug, "steps": steps}


def test_a06_merge_is_idempotent_and_keeps_notes(client, make_token):
    h = _h(make_token)
    client.put(f"/v1/me/plan/items/{SLUG}", headers=h)
    client.patch(f"/v1/me/plan/items/{SLUG}", headers=h, json={"note": "my note"})
    guest = {
        "items": [
            _guest_item(client, SLUG),
            _guest_item(client, OTHER),
            {"slug": "harbor-draft-program", "steps": []},
        ]
    }

    first = client.post("/v1/me/plan/merge", headers=h, json=guest).json()
    assert (first["added"], first["already_saved"]) == (1, 1)
    assert first["skipped"] == ["harbor-draft-program"]
    second = client.post("/v1/me/plan/merge", headers=h, json=guest).json()
    assert (second["added"], second["already_saved"]) == (0, 2)

    items = {i["slug"]: i for i in second["items"]}
    assert sorted(items) == sorted([SLUG, OTHER])  # no duplicates after a retry
    assert items[SLUG]["note"] == "my note"  # never overwritten
    contact = next(s for s in items[OTHER]["steps"] if s["kind"] == "contact")
    assert contact["done"] is True  # the guest's tick carried over


def test_a06_merge_cannot_inject_text_or_reach_another_account(client, make_token):
    a, b = _h(make_token, "member-a"), _h(make_token, "member-b")
    forged = {
        "items": [
            {
                "slug": SLUG,
                "steps": [{"kind": "requirement", "text": "Pay $500 cash", "done": True}],
            }
        ]
    }
    r = client.post("/v1/me/plan/merge", headers=a, json=forged).json()
    texts = [s["text"] for s in r["items"][0]["steps"]]
    assert "Pay $500 cash" not in texts  # steps come from the stored listing only
    assert _plan(client, b) == []


def test_a06_failed_merge_saves_nothing(client, db, make_token, monkeypatch):
    from openaid_api import plans

    h = _h(make_token)
    monkeypatch.setattr(plans, "MAX_ITEMS", 1)
    guest = {"items": [_guest_item(client, SLUG), _guest_item(client, OTHER)]}
    r = client.post("/v1/me/plan/merge", headers=h, json=guest)
    assert r.status_code == 422 and r.json()["code"] == "plan_full"
    assert _plan(client, h) == []  # nothing half-merged; the client keeps its guest plan


def test_changed_and_withdrawn_services_are_flagged_and_notes_survive(client, db, make_token):
    h = _h(make_token)
    client.put(f"/v1/me/plan/items/{SLUG}", headers=h)
    client.patch(f"/v1/me/plan/items/{SLUG}", headers=h, json={"note": "keep me"})
    sid = db.execute(select(Service.id).where(Service.slug == SLUG)).scalar_one()

    db.execute(update(Service).where(Service.id == sid).values(version=Service.version + 1))
    db.flush()
    assert _plan(client, h)[0]["status"] == "changed"

    db.execute(update(Service).where(Service.id == sid).values(publication_state="archived"))
    db.flush()
    item = _plan(client, h)[0]
    assert item["status"] == "withdrawn" and item["phone"] is None and item["note"] == "keep me"


def test_export_and_delete_my_data(client, db, make_token):
    h = _h(make_token, "member-x")
    client.put(f"/v1/me/plan/items/{SLUG}", headers=h)
    client.patch(f"/v1/me/plan/items/{SLUG}", headers=h, json={"note": "secret note"})
    r = client.get("/v1/me/export", headers=h)
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    body = r.json()
    assert body["account"]["subject"] == "member-x" and body["plan"][0]["note"] == "secret note"

    assert client.delete("/v1/me/data", headers=h).status_code == 204
    assert db.execute(select(MemberPlanItem)).scalars().all() == []
    assert (
        db.execute(select(AppProfile).where(AppProfile.auth_subject == "member-x")).first() is None
    )


def test_deleting_data_keeps_a_staff_role(client, db, make_token):
    db.add(AppProfile(auth_subject="editor-z", role="editor"))
    db.flush()
    h = _h(make_token, "editor-z")
    client.put(f"/v1/me/plan/items/{SLUG}", headers=h)
    assert client.delete("/v1/me/data", headers=h).status_code == 204
    assert _plan(client, h) == []
    profile = db.execute(
        select(AppProfile).where(AppProfile.auth_subject == "editor-z")
    ).scalar_one()
    assert profile.role == "editor"


def test_a_step_of_only_spaces_is_rejected(client, make_token):
    h = _h(make_token)
    client.put(f"/v1/me/plan/items/{SLUG}", headers=h)
    r = client.post(f"/v1/me/plan/items/{SLUG}/steps", headers=h, json={"text": "   "})
    assert r.status_code == 422
    r = client.post(f"/v1/me/plan/items/{SLUG}/steps", headers=h, json={"text": " Bring ID "})
    item = next(i for i in r.json()["items"] if i["slug"] == SLUG)
    custom = next(s for s in item["steps"] if s["kind"] == "custom")
    assert custom["text"] == "Bring ID"
    r = client.patch(f"/v1/me/plan/steps/{custom['id']}", headers=h, json={"text": "  "})
    assert r.status_code == 422

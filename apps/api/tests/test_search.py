from sqlalchemy import select

from openaid_api.models import Service, ServiceArea
from tests.conftest import search, slugs


def test_a02_filters_reach_backend(client):
    res = search(client, categories=["legal"], area="IL-kane", languages=["es"])
    assert slugs(res)[0] == "riverbend-immigration-consultations"
    assert all("legal" in i["categories"] for i in res["items"])
    assert all("es" in i["languages"] for i in res["items"])


def test_a03_unknown_fee_is_not_free(client):
    free = search(client, fees=["free"], page_size=50)
    assert all(i["fee_status"] == "free" for i in free["items"])
    assert "harbor-citizenship-workshops" not in slugs(free)

    with_unknown = search(client, fees=["free"], include_unknown=True, page_size=50)
    card = next(i for i in with_unknown["items"] if i["slug"] == "harbor-citizenship-workshops")
    assert card["fee_status"] == "unknown"
    assert {"code": "fee_unknown", "value": None} in card["reasons"]


def test_a03_unlisted_languages_are_unknown_not_english(client):
    res = search(client, q="citizenship workshops")
    card = next(i for i in res["items"] if i["slug"] == "harbor-citizenship-workshops")
    assert card["languages"] is None
    en = search(client, languages=["en"], page_size=50)
    assert "harbor-citizenship-workshops" not in slugs(en)


def test_a04_office_location_is_not_coverage(client):
    # Office in Elgin (Kane County) but the provider only serves Cook County.
    kane = search(client, area="IL-kane", page_size=50)
    assert "lakeshore-workers-rights-clinic" not in slugs(kane)
    cook = search(client, area="IL-cook", page_size=50)
    assert "lakeshore-workers-rights-clinic" in slugs(cook)


def test_a04_changing_coverage_removes_from_strict_results(client, db):
    before = search(client, area="IL-kane", categories=["employment"])
    assert "cedar-employment-coaching" in slugs(before)
    svc = db.execute(
        select(Service).where(Service.slug == "cedar-employment-coaching")
    ).scalar_one()
    db.execute(ServiceArea.__table__.delete().where(ServiceArea.service_id == svc.id))
    db.add(ServiceArea(service_id=svc.id, area_type="county", code="IL-will"))
    db.flush()
    after = search(client, area="IL-kane", categories=["employment"])
    assert "cedar-employment-coaching" not in slugs(after)


def test_a04_remote_options_are_labelled(client):
    res = search(client, area="IL-kane", categories=["legal"], languages=["es"])
    by_slug = {i["slug"]: i for i in res["items"]}
    assert {"code": "serves_state", "value": "IL"} in by_slug["prairie-statewide-legal-hotline"][
        "reasons"
    ]
    assert {"code": "serves_nation", "value": "US"} in by_slug["compass-asylum-information"][
        "reasons"
    ]
    assert {"code": "serves_county", "value": "IL-kane"} in by_slug[
        "riverbend-immigration-consultations"
    ]["reasons"]


def test_multi_county_city_requires_all_counties(client):
    res = search(client, area="Aurora", categories=["legal"], languages=["es"])
    assert res["area"]["ambiguous"] is True
    # Riverbend serves Kane and DuPage only; Aurora also spans Will and Kendall.
    assert "riverbend-immigration-consultations" not in slugs(res)
    assert set(slugs(res)) == {"prairie-statewide-legal-hotline", "compass-asylum-information"}


def test_unknown_coverage_only_with_opt_in(client):
    strict = search(client, area="IL-kane", categories=["health"], page_size=50)
    assert "foxriver-family-clinic" not in slugs(strict)
    loose = search(
        client, area="IL-kane", categories=["health"], include_unknown=True, page_size=50
    )
    card = next(i for i in loose["items"] if i["slug"] == "foxriver-family-clinic")
    assert card["coverage"] is None
    assert {"code": "coverage_unknown", "value": None} in card["reasons"]


def test_archived_and_draft_are_hidden(client):
    everything = search(client, page_size=50)
    assert "willow-closed-program" not in slugs(everything)
    assert "harbor-draft-program" not in slugs(everything)
    assert client.get("/v1/resources/willow-closed-program").status_code == 404
    assert client.get("/v1/resources/harbor-draft-program").status_code == 404


def test_pagination_is_stable_and_complete(client):
    total = search(client, page_size=50)["total"]
    seen = []
    for page in range(1, 6):
        seen += slugs(search(client, page=page, page_size=5))
    assert len(seen) == len(set(seen)) == total == 22


def test_empty_results_offer_relaxations(client):
    res = search(client, area="IL-kane", categories=["health"], languages=["ar"])
    assert res["total"] == 0
    filters = {r["filter"] for r in res["relaxations"]}
    assert {"languages", "categories"} <= filters


def test_spanish_text_search(client):
    res = search(client, q="abogado")
    assert "riverbend-immigration-consultations" in slugs(res)


def test_zip_and_unknown_place_ask_for_county(client):
    r = client.post("/v1/resources/search", json={"area": "90210"})
    assert r.status_code == 422 and r.json()["code"] == "zip_not_supported"
    r = client.post("/v1/resources/search", json={"area": "60505"})  # Aurora, Kane County
    assert r.status_code == 200 and r.json()["area"]["counties"] == ["IL-kane"]
    r = client.post("/v1/resources/search", json={"area": "Springfield"})
    assert r.status_code == 422 and r.json()["code"] == "unknown_area"
    assert "Springfield" not in r.text  # input is not echoed back


def test_validation_errors_do_not_echo_query(client):
    r = client.post("/v1/resources/search", json={"q": "my A-number is 123" * 20})
    assert r.status_code == 422
    assert r.json()["code"] == "validation_error"
    assert "A-number" not in r.text


def test_detail_has_source_evidence(client):
    d = client.get("/v1/resources/riverbend-immigration-consultations").json()
    assert d["sources"][0]["publisher"]
    assert d["sources"][0]["url"].startswith("https://")
    assert d["human_reviewed_at"] is None and d["review_state"] == "source_checked"
    assert d["locations"][0]["city"] == "Aurora"


def test_health(client):
    assert client.get("/health/live").json()["status"] == "ok"
    assert client.get("/health/ready").json()["database"] == "ok"


def test_nearest_sort_orders_by_office_distance_from_the_zip(client):
    # 60123 is in Elgin (Kane County). Demo offices: Aurora for Kane services, Elgin for a
    # Cook-only clinic and for a clinic with unknown coverage.
    res = search(client, area="60123", sort="nearest", page_size=50)
    assert res["sort"] == "nearest" and res["area"]["kind"] == "zip"
    miles = [i["distance_miles"] for i in res["items"]]
    known = [m for m in miles if m is not None]
    assert known and known == sorted(known)
    # Services without a mapped office (statewide lines) come after every distance.
    assert miles[: len(known)] == known
    assert all(m is None for m in miles[len(known) :])
    assert slugs(res)[0] in {
        "riverbend-immigration-consultations",
        "cedar-employment-coaching",
        "brightwater-esl",
    }
    assert 15 < known[0] < 25  # Elgin to Aurora is roughly 19 miles in a straight line


def test_a04_a_nearby_office_never_implies_coverage(client):
    # Both Elgin offices are closer to 60123 than any Kane service, yet neither covers Kane.
    res = search(client, area="60123", sort="nearest", page_size=50)
    assert "lakeshore-workers-rights-clinic" not in slugs(res)
    assert "foxriver-family-clinic" not in slugs(res)
    assert res["total"] == search(client, area="IL-kane", page_size=50)["total"]


def test_distances_need_a_zip_and_relevance_stays_the_default(client):
    by_zip = search(client, area="60123", page_size=50)
    assert by_zip["sort"] == "relevance"
    assert any(i["distance_miles"] is not None for i in by_zip["items"])
    county = search(client, area="IL-kane", sort="nearest", page_size=50)
    assert county["sort"] == "relevance" and county["area"]["kind"] == "county"
    assert all(i["distance_miles"] is None for i in county["items"])
    assert slugs(county) == slugs(search(client, area="IL-kane", page_size=50))


def test_cards_and_detail_carry_office_points(client):
    res = search(client, area="IL-kane", categories=["legal"], languages=["es"])
    card = res["items"][0]
    assert card["slug"] == "riverbend-immigration-consultations"
    assert len(card["points"]) == 1 and 41 < card["points"][0]["lat"] < 43
    hotline = search(client, q="statewide immigration legal hotline")["items"][0]
    assert hotline["points"] == []
    detail = client.get("/v1/resources/riverbend-immigration-consultations").json()
    assert detail["locations"][0]["latitude"] == card["points"][0]["lat"]


def test_town_searches_measure_distances_from_the_town(client):
    # Geneva is in Kane County only; distances come from its Census point (D-040).
    res = search(client, area="Geneva", sort="nearest", page_size=50)
    assert res["sort"] == "nearest"
    assert res["area"]["kind"] == "city" and res["area"]["distances"] is True
    known = [i["distance_miles"] for i in res["items"] if i["distance_miles"] is not None]
    assert known and known == sorted(known)
    # Same services as the county search: the town only changes the order.
    county = search(client, area="IL-kane", page_size=50)
    assert county["area"]["distances"] is False
    assert sorted(slugs(res)) == sorted(slugs(county))


def test_a_zip_typed_with_the_words_becomes_the_area(client):
    # 60505 is Aurora, Kane County. Before D-042 "legal help near 60505" ignored the ZIP.
    res = search(client, q="legal help near 60505", page_size=50)
    assert res["area"]["counties"] == ["IL-kane"] and res["area"]["from_query"] is True
    assert "willow-immigration-services" not in slugs(res)  # Will County only
    assert "riverbend-immigration-consultations" in slugs(res)
    assert any(i["distance_miles"] is not None for i in res["items"])
    # Only the ZIP: every Kane result, as if it had been typed in the area field.
    only = search(client, q="60505", page_size=50)
    assert only["total"] == search(client, area="60505", page_size=50)["total"] > 0


def test_a_chosen_area_wins_over_a_zip_in_the_words(client):
    res = search(client, q="legal 60505", area="IL-will", page_size=50)
    assert res["area"]["counties"] == ["IL-will"] and res["area"]["from_query"] is False
    assert "willow-immigration-services" in slugs(res)


def test_cards_carry_a_short_summary_and_phone(client):
    from openaid_api.main import SUMMARY_CHARS, _summary

    res = search(client, page_size=50)
    for card in res["items"]:
        assert card["summary"], card["slug"]
        assert len(card["summary"]) <= SUMMARY_CHARS + 1
    assert any(card["phone"] for card in res["items"])

    assert _summary(None) is None
    assert _summary("Free classes.  Two  levels. Evenings.") == "Free classes."
    long = "word " * 100
    cut = _summary(long)
    assert cut is not None and cut.endswith("…") and len(cut) <= SUMMARY_CHARS + 1

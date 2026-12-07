from sqlalchemy import text

from openaid_api import ratelimit


def _tight(monkeypatch, per_client=2, global_=100):
    monkeypatch.setattr(
        ratelimit,
        "limits",
        lambda: {
            "search": ratelimit.Limit(per_client, global_, 60),
            "correction": ratelimit.Limit(per_client, global_, 3600),
        },
    )


def test_search_is_limited_per_client_with_retry_after(client, monkeypatch):
    _tight(monkeypatch)
    for _ in range(2):
        assert client.post("/v1/resources/search", json={}).status_code == 200
    r = client.post("/v1/resources/search", json={})
    assert r.status_code == 429
    assert r.json()["code"] == "rate_limited"
    assert 1 <= int(r.headers["Retry-After"]) <= 60


def test_global_limit_applies_across_clients(client, monkeypatch):
    _tight(monkeypatch, per_client=100, global_=3)
    codes = [
        client.post(
            "/v1/resources/search", json={}, headers={"x-forwarded-for": f"10.0.0.{i}"}
        ).status_code
        for i in range(4)
    ]
    assert codes == [200, 200, 200, 429]


def test_corrections_are_limited(client, monkeypatch):
    _tight(monkeypatch)
    body = {"field": "phone", "message": "The number is disconnected."}
    url = "/v1/resources/riverbend-immigration-consultations/corrections"
    assert client.post(url, json=body).status_code == 201
    assert client.post(url, json=body).status_code == 201
    assert client.post(url, json=body).status_code == 429


def test_raw_addresses_are_not_stored(client, db):
    client.post("/v1/resources/search", json={})
    keys = db.execute(text("SELECT key FROM rate_limit_buckets")).scalars().all()
    assert keys and not any("testclient" in k or "127.0.0.1" in k for k in keys)

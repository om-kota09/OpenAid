"""Local identity stand-in (D-030): development mode only, same token checks as real sign-in."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from openaid_api.config import ConfigError, Mode, Settings, get_settings
from openaid_api.models import AppProfile

PASSWORD = "local-dev-password"


@pytest.mark.parametrize("mode", [Mode.demo, Mode.production])
def test_dev_auth_is_refused_outside_development(mode):
    settings = Settings(mode=mode, dev_auth_enabled=True, dev_auth_password=PASSWORD)
    with pytest.raises(ConfigError):
        settings.validate_for_mode()


def test_dev_auth_needs_a_real_password():
    for password in (None, "short"):
        settings = Settings(
            mode=Mode.development, dev_auth_enabled=True, dev_auth_password=password
        )
        with pytest.raises(ConfigError):
            settings.validate_for_mode()


def test_dev_auth_routes_do_not_exist_by_default(client):
    r = client.post("/dev-auth/auth/v1/token?grant_type=password", json={})
    assert r.status_code == 404


@pytest.fixture
def dev_client(db, monkeypatch) -> Iterator[TestClient]:
    from openaid_api.db import get_session
    from openaid_api.main import create_app

    monkeypatch.setenv("OPENAID_MODE", "development")
    monkeypatch.setenv("OPENAID_DEV_AUTH_ENABLED", "true")
    monkeypatch.setenv("OPENAID_DEV_AUTH_PASSWORD", PASSWORD)
    get_settings.cache_clear()
    try:
        app = create_app()
        app.dependency_overrides[get_session] = lambda: db
        with TestClient(app) as c:
            yield c
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def _sign_in(c: TestClient, email: str, password: str = PASSWORD):
    return c.post(
        "/dev-auth/auth/v1/token?grant_type=password",
        json={"email": email, "password": password},
    )


def test_capabilities_point_the_browser_at_dev_auth(dev_client):
    caps = dev_client.get("/v1/capabilities").json()
    assert caps["accounts"] is True
    assert caps["auth"] == {"url": "/api/dev-auth/auth/v1", "public_key": None}


def test_wrong_password_is_rejected(dev_client):
    r = _sign_in(dev_client, "editor@example.org", "not-the-password")
    assert r.status_code == 400 and r.json()["error_code"] == "invalid_credentials"


def test_sign_in_then_role_comes_from_the_server(dev_client, db):
    session = _sign_in(dev_client, "Editor@Example.org").json()
    assert session["user"]["id"] == "dev:editor@example.org"
    headers = {"Authorization": f"Bearer {session['access_token']}"}

    # A fresh account is a member: the editor queue is refused.
    assert dev_client.get("/v1/admin/me", headers=headers).status_code == 403

    # Granting the role on the server (what `cli grant-role` does) is what makes an editor.
    profile = db.query(AppProfile).filter_by(auth_subject="dev:editor@example.org").one()
    profile.role = "editor"
    db.flush()
    me = dev_client.get("/v1/admin/me", headers=headers)
    assert me.status_code == 200 and me.json()["role"] == "editor"


def test_refresh_tokens_are_single_use_and_logout_revokes_them(dev_client):
    first = _sign_in(dev_client, "a@example.org").json()
    grant = "/dev-auth/auth/v1/token?grant_type=refresh_token"
    second = dev_client.post(grant, json={"refresh_token": first["refresh_token"]})
    assert second.status_code == 200
    reused = dev_client.post(grant, json={"refresh_token": first["refresh_token"]})
    assert reused.status_code == 400

    token = second.json()
    out = dev_client.post(
        "/dev-auth/auth/v1/logout", headers={"Authorization": f"Bearer {token['access_token']}"}
    )
    assert out.status_code == 204
    after = dev_client.post(grant, json={"refresh_token": token["refresh_token"]})
    assert after.status_code == 400


def test_a_token_signed_elsewhere_is_rejected(dev_client, make_token):
    # Signed by the test key with the dev issuer: the signature does not verify.
    forged = make_token(sub="dev:editor@example.org", iss="openaid-dev-auth")
    r = dev_client.get("/v1/admin/me", headers={"Authorization": f"Bearer {forged}"})
    assert r.status_code == 401


def test_emailed_link_is_logged_for_localhost_only(dev_client, caplog):
    import logging

    caplog.set_level(logging.WARNING, logger="openaid.devauth")
    ok = dev_client.post(
        "/dev-auth/auth/v1/otp?redirect_to=http://localhost:3000/en/auth/callback",
        json={"email": "member@example.org", "create_user": True},
    )
    assert ok.status_code == 200
    assert "localhost:3000/en/auth/callback#access_token=" in caplog.text
    elsewhere = dev_client.post(
        "/dev-auth/auth/v1/otp?redirect_to=https://evil.example/callback",
        json={"email": "member@example.org"},
    )
    assert elsewhere.status_code == 400

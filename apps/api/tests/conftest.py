"""Integration tests run against a real PostgreSQL database (never SQLite).

OPENAID_TEST_DATABASE_URL defaults to a local openaid_test database. The schema
is rebuilt with Alembic once per session, the synthetic demo fixture is imported,
and every test runs inside a transaction that is rolled back afterwards.
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

TEST_URL = os.environ.get(
    "OPENAID_TEST_DATABASE_URL", "postgresql+psycopg://openaid@localhost:5432/openaid_test"
)
os.environ["OPENAID_DATABASE_URL"] = TEST_URL
os.environ["OPENAID_MODE"] = "demo"
os.environ["OPENAID_VISIBLE_DATASETS"] = "demo"
# Auth is exercised through the real validation code with a locally generated key set;
# the JWKS URL is never fetched because get_key_source is overridden below.
os.environ["OPENAID_AUTH_JWKS_URL"] = "https://auth.test/.well-known/jwks.json"
os.environ["OPENAID_AUTH_ISSUER"] = "https://auth.test/auth/v1"
os.environ["OPENAID_AUTH_AUDIENCE"] = "authenticated"

# Tests configure themselves through the environment above; a developer's apps/api/.env
# (identity provider, assistant key) must not leak into them.
from openaid_api.config import Settings  # noqa: E402

Settings.model_config["env_file"] = None

API_DIR = Path(__file__).resolve().parents[1]
FIXTURE = API_DIR.parents[1] / "data" / "fixtures" / "demo.json"


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    eng = create_engine(TEST_URL)
    with eng.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", TEST_URL)
    command.upgrade(cfg, "head")

    from openaid_api.importer import import_payload, load_file

    with Session(eng) as session:
        report = import_payload(session, load_file(FIXTURE), dry_run=False)
        assert report.summary() == {"created": 24}
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    conn = engine.connect()
    trans = conn.begin()
    session = Session(bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False)
    yield session
    session.close()
    trans.rollback()
    conn.close()


class StaticKeys:
    def __init__(self, public_key: object):
        self.public_key = public_key

    def key_for(self, token: str) -> object:
        return self.public_key


@pytest.fixture(scope="session")
def signing_key():
    from cryptography.hazmat.primitives.asymmetric import ec

    return ec.generate_private_key(ec.SECP256R1())


@pytest.fixture
def make_token(signing_key):
    import time

    import jwt

    def _make(sub: str = "user-a", key=None, alg: str = "ES256", **claims) -> str:
        now = int(time.time())
        payload = {
            "sub": sub,
            "iss": "https://auth.test/auth/v1",
            "aud": "authenticated",
            "iat": now,
            "exp": now + 600,
            **claims,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        return jwt.encode(payload, key or signing_key, algorithm=alg)

    return _make


@pytest.fixture
def client(db: Session, signing_key) -> Iterator[TestClient]:
    from openaid_api.auth import get_key_source
    from openaid_api.db import get_session
    from openaid_api.main import app

    app.dependency_overrides[get_session] = lambda: db
    app.dependency_overrides[get_key_source] = lambda: StaticKeys(signing_key.public_key())
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def search(client: TestClient, **body) -> dict:
    r = client.post("/v1/resources/search", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def slugs(result: dict) -> list[str]:
    return [item["slug"] for item in result["items"]]

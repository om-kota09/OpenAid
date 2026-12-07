"""Identity boundary.

Tokens come from the configured identity provider (Supabase Auth by default) and are
verified with its published JWKS: signature, algorithm allowlist, issuer, audience,
expiry and subject are all required. Unknown key ids trigger a JWKS refresh, which
handles key rotation. Roles are read from app_profiles on the server; any role claim
inside a token is ignored.
"""

from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

import jwt
from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_session
from .models import AppProfile


class AuthError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


class KeySource(Protocol):
    def key_for(self, token: str) -> object: ...


class JwksKeySource:
    def __init__(self, url: str):
        self._client = jwt.PyJWKClient(url, cache_keys=True, lifespan=300, timeout=5)

    def key_for(self, token: str) -> object:
        return self._client.get_signing_key_from_jwt(token).key


@lru_cache
def _jwks_source() -> JwksKeySource:
    url = get_settings().auth_jwks_url
    assert url
    return JwksKeySource(url)


def get_key_source() -> KeySource | None:
    """FastAPI dependency; tests override it with a local key set."""
    settings = get_settings()
    if settings.dev_auth_enabled:
        from .devauth import key_source

        return key_source
    return _jwks_source() if settings.auth_configured else None


@dataclass(frozen=True)
class Principal:
    profile_id: int
    subject: str
    role: str


def verify_token(token: str, keys: KeySource) -> dict:
    settings = get_settings()
    try:
        key = keys.key_for(token)
        return jwt.decode(
            token,
            key=key,  # type: ignore[arg-type]
            algorithms=settings.auth_algorithms,
            audience=settings.token_audience,
            issuer=settings.token_issuer,
            leeway=30,
            options={"require": ["exp", "iat", "sub", "aud", "iss"]},
        )
    except jwt.ExpiredSignatureError:
        raise AuthError(
            401, "session_expired", "Your session has expired. Please sign in again."
        ) from None
    except (jwt.PyJWTError, ValueError):
        raise AuthError(401, "invalid_token", "Sign-in could not be verified.") from None


def current_principal(
    request: Request,
    session: Session = Depends(get_session),
    keys: KeySource | None = Depends(get_key_source),
) -> Principal:
    if keys is None or not get_settings().auth_configured:
        raise AuthError(503, "accounts_unavailable", "Accounts are not available right now.")
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise AuthError(401, "not_signed_in", "Please sign in.")
    claims = verify_token(token, keys)
    subject = str(claims["sub"])
    profile = session.execute(
        select(AppProfile).where(AppProfile.auth_subject == subject)
    ).scalar_one_or_none()
    if profile is None:
        profile = AppProfile(auth_subject=subject, role="member")
        session.add(profile)
        session.commit()
    return Principal(profile_id=profile.id, subject=subject, role=profile.role)


def require_editor(principal: Principal = Depends(current_principal)) -> Principal:
    if principal.role not in ("editor", "admin"):
        raise AuthError(403, "forbidden", "You don't have permission to do this.")
    return principal

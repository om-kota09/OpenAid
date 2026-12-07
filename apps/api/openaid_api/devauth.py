"""Local stand-in for Supabase Auth, for development without an identity provider project.

Only mounted when OPENAID_DEV_AUTH_ENABLED is set, and config refuses that outside
development mode (docs/DECISIONS.md D-030). It implements the small part of the Supabase
Auth (GoTrue) REST API the web app uses, so the browser code is the same for both:

    POST /dev-auth/auth/v1/token?grant_type=password       {"email", "password"}
    POST /dev-auth/auth/v1/token?grant_type=refresh_token  {"refresh_token"}
    POST /dev-auth/auth/v1/logout
    POST /dev-auth/auth/v1/otp?redirect_to=...                {"email"}

The emailed-link sign-in (/otp) sends no email: it writes the link to the API console, and
only for localhost addresses, so a developer can open it.

Any email signs in with the shared OPENAID_DEV_AUTH_PASSWORD. The subject is "dev:<email>",
so `cli grant-role dev:<email> editor` makes a local editor. Tokens are ES256, signed with a
key generated per process (restarting the API signs everyone out), and verified by the same
code path as real tokens (auth.verify_token).
"""

import hmac
import logging
import secrets
import time
from typing import Any
from urllib.parse import urlencode, urlsplit

import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from .config import DEV_AUTH_AUDIENCE, DEV_AUTH_ISSUER, get_settings

ACCESS_TTL_SECONDS = 3600
_private_key = ec.generate_private_key(ec.SECP256R1())
_refresh_tokens: dict[str, str] = {}  # refresh token -> email, in memory only


class _Keys:
    def key_for(self, token: str) -> object:
        return _private_key.public_key()


key_source = _Keys()
router = APIRouter(prefix="/dev-auth/auth/v1", include_in_schema=False)


class TokenBody(BaseModel):
    model_config = ConfigDict(extra="ignore")
    email: str | None = Field(default=None, max_length=254)
    password: str | None = Field(default=None, max_length=200)
    refresh_token: str | None = Field(default=None, max_length=200)


def _error(status: int, code: str, message: str) -> JSONResponse:
    # Same shape as Supabase Auth errors.
    return JSONResponse(
        status_code=status, content={"code": status, "error_code": code, "msg": message}
    )


def _session(email: str) -> dict[str, Any]:
    now = int(time.time())
    subject = f"dev:{email}"
    token = jwt.encode(
        {
            "sub": subject,
            "email": email,
            "iss": DEV_AUTH_ISSUER,
            "aud": DEV_AUTH_AUDIENCE,
            "iat": now,
            "exp": now + ACCESS_TTL_SECONDS,
            "role": "authenticated",  # ignored by the API, like Supabase's own role claim
        },
        _private_key,
        algorithm="ES256",
    )
    refresh = secrets.token_urlsafe(32)
    _refresh_tokens[refresh] = email
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": ACCESS_TTL_SECONDS,
        "expires_at": now + ACCESS_TTL_SECONDS,
        "refresh_token": refresh,
        "user": {"id": subject, "email": email},
    }


@router.post("/token")
def token(body: TokenBody, grant_type: str = Query(...)) -> JSONResponse:
    if grant_type == "password":
        expected = get_settings().dev_auth_password or ""
        email = (body.email or "").strip().lower()
        ok = bool(expected) and hmac.compare_digest(
            (body.password or "").encode(), expected.encode()
        )
        if not ok or "@" not in email:
            return _error(400, "invalid_credentials", "Invalid login credentials")
        return JSONResponse(_session(email))
    if grant_type == "refresh_token":
        owner = _refresh_tokens.pop(body.refresh_token or "", "")  # single use
        if not owner:
            return _error(400, "refresh_token_not_found", "Invalid Refresh Token")
        return JSONResponse(_session(owner))
    return _error(400, "unsupported_grant_type", "Unsupported grant type")


log = logging.getLogger("openaid.devauth")


class OtpBody(BaseModel):
    model_config = ConfigDict(extra="ignore")
    email: str = Field(max_length=254)


@router.post("/otp")
def otp(body: OtpBody, redirect_to: str = Query(...)) -> JSONResponse:
    email = body.email.strip().lower()
    host = urlsplit(redirect_to).hostname
    if "@" not in email or host not in ("localhost", "127.0.0.1"):
        return _error(400, "validation_failed", "Unable to validate email address or redirect")
    s = _session(email)
    fragment = urlencode(
        {
            "access_token": s["access_token"],
            "refresh_token": s["refresh_token"],
            "expires_in": s["expires_in"],
            "expires_at": s["expires_at"],
            "token_type": "bearer",
            "type": "magiclink",
        }
    )
    # Development only: the "email" is this console line.
    log.warning("DEV SIGN-IN LINK for %s: %s#%s", email, redirect_to, fragment)
    return JSONResponse({})


@router.post("/logout", status_code=204)
def logout(request: Request) -> Response:
    # Access tokens stay valid until they expire, as with Supabase; refresh tokens for this
    # user are revoked.
    header = request.headers.get("authorization", "")
    try:
        claims = jwt.decode(
            header.partition(" ")[2],
            _private_key.public_key(),
            algorithms=["ES256"],
            audience=DEV_AUTH_AUDIENCE,
            issuer=DEV_AUTH_ISSUER,
        )
        email = str(claims.get("email", ""))
    except jwt.PyJWTError:
        email = ""
    for refresh, owner in list(_refresh_tokens.items()):
        if owner == email:
            _refresh_tokens.pop(refresh, None)
    return Response(status_code=204)

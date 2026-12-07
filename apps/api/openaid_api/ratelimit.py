"""Fixed-window rate limits stored in PostgreSQL, so every API instance shares them.

Client identity is a salted hash of the connecting address; raw IPs are never stored.
Each check increments per-client and global counters atomically (INSERT .. ON CONFLICT).
"""

import hashlib
import time
from dataclasses import dataclass

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from .config import get_settings


@dataclass(frozen=True)
class Limit:
    per_client: int
    global_: int
    window_seconds: int


def limits() -> dict[str, Limit]:
    s = get_settings()
    return {
        "search": Limit(s.search_rate_per_minute, s.search_rate_per_minute * 50, 60),
        "correction": Limit(s.correction_rate_per_hour, s.correction_rate_per_hour * 20, 3600),
        "ask": Limit(s.assistant_rate_per_minute, s.assistant_rate_per_minute * 50, 60),
        "text": Limit(s.texting_rate_per_hour, s.texting_rate_per_hour * 50, 3600),
    }


class RateLimited(Exception):
    def __init__(self, retry_after: int):
        self.retry_after = retry_after


def client_address(request: Request) -> str:
    hops = get_settings().trusted_proxy_hops
    if hops > 0:
        forwarded = [
            p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()
        ]
        if len(forwarded) >= hops:
            return forwarded[-hops]
    return request.client.host if request.client else "unknown"


def _client_key(request: Request) -> str:
    salt = get_settings().rate_limit_salt
    return hashlib.sha256(f"{salt}:{client_address(request)}".encode()).hexdigest()[:32]


_UPSERT = text(
    "INSERT INTO rate_limit_buckets (key, window_start, count) VALUES (:key, :window, 1) "
    "ON CONFLICT (key, window_start) DO UPDATE SET count = rate_limit_buckets.count + 1 "
    "RETURNING count"
)


def check(session: Session, request: Request, name: str, now: float | None = None) -> None:
    check_key(session, name, _client_key(request), now)


def check_key(session: Session, name: str, client_key: str, now: float | None = None) -> None:
    """Like check(), for clients identified by something other than their address."""
    limit = limits()[name]
    now = time.time() if now is None else now
    window = int(now // limit.window_seconds) * limit.window_seconds
    retry_after = max(1, window + limit.window_seconds - int(now))
    client = session.execute(
        _UPSERT, {"key": f"{name}:c:{client_key}", "window": window}
    ).scalar_one()
    total = session.execute(_UPSERT, {"key": f"{name}:g", "window": window}).scalar_one()
    # Opportunistic cleanup keeps the table small without a scheduler.
    if client == 1:
        session.execute(
            text("DELETE FROM rate_limit_buckets WHERE window_start < :cutoff"),
            {"cutoff": window - 86400},
        )
    session.commit()
    if client > limit.per_client or total > limit.global_:
        raise RateLimited(retry_after)

"""Daily provider budget, reserved atomically before every billable call.

Reservations run on their own connection and commit immediately, so concurrent requests and
retries (the repair attempt reserves again) all see each other. The conditional UPDATE only
succeeds while both the call and token caps hold; PostgreSQL re-checks the condition after
waiting for a concurrent writer's row lock. No prices are configured, so no cost is reported.
"""

from datetime import UTC, date, datetime

from sqlalchemy import Engine, text

_ENSURE = text(
    "INSERT INTO provider_usage (provider, day, calls, tokens) VALUES (:p, :d, 0, 0) "
    "ON CONFLICT (provider, day) DO NOTHING"
)
_RESERVE = text(
    "UPDATE provider_usage SET calls = calls + 1, tokens = tokens + :t "
    "WHERE provider = :p AND day = :d AND calls + 1 <= :max_calls AND tokens + :t <= :max_tokens "
    "RETURNING calls"
)
_SETTLE = text(
    "UPDATE provider_usage SET tokens = GREATEST(0, tokens + :delta) "
    "WHERE provider = :p AND day = :d"
)


# Reservations refused in this process, so an evaluation can tell an answer the model wrote
# from one that a spent budget turned into a fallback (D-059).
refusals = 0


def today() -> date:
    return datetime.now(UTC).date()


def reserve(
    engine: Engine,
    provider: str,
    tokens: int,
    max_calls: int,
    max_tokens: int,
    day: date | None = None,
) -> bool:
    day = day or today()
    with engine.begin() as conn:
        conn.execute(_ENSURE, {"p": provider, "d": day})
        row = conn.execute(
            _RESERVE,
            {
                "p": provider,
                "d": day,
                "t": tokens,
                "max_calls": max_calls,
                "max_tokens": max_tokens,
            },
        ).first()
    if row is None:
        global refusals
        refusals += 1
    return row is not None


def settle(
    engine: Engine, provider: str, reserved: int, used: int, day: date | None = None
) -> None:
    if used == reserved:
        return
    with engine.begin() as conn:
        conn.execute(_SETTLE, {"p": provider, "d": day or today(), "delta": used - reserved})

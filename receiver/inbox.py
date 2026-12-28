"""The inbox: events are saved first and worked on later."""

from dataclasses import dataclass
from typing import Any

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

Connection = AsyncConnection[Any]


@dataclass(frozen=True)
class Claim:
    event_id: str
    payload: dict[str, Any]
    attempt: int


async def save(conn: Connection, event_id: str, payload: dict[str, Any]) -> bool:
    """Write the event down. Returns False if we already had it."""
    result = await conn.execute(
        "INSERT INTO inbox (id, payload) VALUES (%s, %s) ON CONFLICT (id) DO NOTHING",
        (event_id, Jsonb(payload)),
    )
    return result.rowcount == 1


async def claim(conn: Connection, limit: int, lease_seconds: float, max_attempts: int) -> list[Claim]:
    """Take up to `limit` waiting events for `lease_seconds`.

    SKIP LOCKED lets several workers do this at once without waiting for each
    other. The attempt is counted before the work starts, so an event that
    crashes the worker still uses up a try.
    """
    rows = await conn.execute(
        """
        WITH next AS MATERIALIZED (
            SELECT id FROM inbox
            WHERE status = 'waiting' AND attempts < %s AND run_after <= now()
              AND (locked_until IS NULL OR locked_until < now())
            ORDER BY run_after
            LIMIT %s
            FOR UPDATE SKIP LOCKED
        )
        UPDATE inbox
        SET attempts = attempts + 1, locked_until = now() + make_interval(secs => %s)
        FROM next WHERE inbox.id = next.id
        RETURNING inbox.id, inbox.payload, inbox.attempts
        """,
        (max_attempts, limit, lease_seconds),
    )
    return [Claim(*row) for row in await rows.fetchall()]


async def mark_done(conn: Connection, claim: Claim) -> bool:
    """Returns False if another worker has taken the event over since.

    Call this in the same transaction as the work, and roll back on False.
    """
    result = await conn.execute(
        """
        UPDATE inbox SET status = 'done', locked_until = NULL
        WHERE id = %s AND attempts = %s AND status = 'waiting'
        """,
        (claim.event_id, claim.attempt),
    )
    return result.rowcount == 1


async def retry_later(conn: Connection, claim: Claim, error: str) -> None:
    """Wait 1, 2, 4... seconds before the next try, up to 5 minutes."""
    delay = min(2 ** (claim.attempt - 1), 300)
    await conn.execute(
        """
        UPDATE inbox
        SET run_after = now() + make_interval(secs => %s), locked_until = NULL, last_error = %s
        WHERE id = %s AND attempts = %s AND status = 'waiting'
        """,
        (delay, error, claim.event_id, claim.attempt),
    )


async def set_aside_used_up(conn: Connection, max_attempts: int) -> int:
    """Set aside events that have used all their tries, for a person to look at.

    A crashed worker cannot do this itself, so it runs as a regular check.
    """
    result = await conn.execute(
        """
        UPDATE inbox SET status = 'set_aside'
        WHERE status = 'waiting' AND attempts >= %s AND (locked_until IS NULL OR locked_until < now())
        """,
        (max_attempts,),
    )
    return result.rowcount

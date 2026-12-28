"""Compares what the payment company sent with what the shop did."""

import asyncio
import time
from collections.abc import Sequence
from dataclasses import dataclass
from importlib.resources import files
from typing import Any

from psycopg import AsyncConnection

from payments.provider import Event

Connection = AsyncConnection[Any]


@dataclass(frozen=True)
class Outcome:
    """Broken events are left out of everything except `broken`."""

    sent: int
    never_accepted: int
    """The sender gave up on these."""
    lost: int
    """Never credited."""
    doubled: int
    """Credited more than once."""
    broken: int


async def connect(database_url: str) -> Connection:
    return await AsyncConnection.connect(database_url, autocommit=True)


async def reset(conn: Connection) -> None:
    schema = files("receiver").joinpath("schema.sql").read_bytes()
    await conn.execute(schema)
    await conn.execute("TRUNCATE credits, inbox, seen_events, subscriptions")


async def one_number(conn: Connection, query: str) -> int:
    row = await (await conn.execute(query)).fetchone()
    assert row is not None
    return int(row[0])


async def settle(conn: Connection, quiet_seconds: float, give_up_after: float = 120) -> None:
    """Wait until the inbox is empty and no credit has been added for a while."""
    deadline = time.monotonic() + give_up_after
    last, since = -1, time.monotonic()
    while time.monotonic() < deadline:
        waiting = await one_number(conn, "SELECT count(*) FROM inbox WHERE status = 'waiting'")
        credits = await one_number(conn, "SELECT count(*) FROM credits")
        if waiting or credits != last:
            last, since = credits, time.monotonic()
        elif time.monotonic() - since >= quiet_seconds:
            return
        await asyncio.sleep(0.1)
    raise TimeoutError("work was still going on when time ran out")


async def compare(conn: Connection, events: Sequence[Event]) -> Outcome:
    rows = await (await conn.execute("SELECT event_id, count(*) FROM credits GROUP BY event_id")).fetchall()
    credited: dict[str, int] = dict(rows)
    unknown = credited.keys() - {event.id for event in events}
    if unknown:
        raise RuntimeError(f"credits for events that were never sent: {sorted(unknown)[:3]}")
    good = [event for event in events if not event.broken]
    if len(good) != len(events) and credited.keys() & {event.id for event in events if event.broken}:
        raise RuntimeError("an event that cannot be processed was credited")
    return Outcome(
        sent=len(good),
        never_accepted=sum(not event.accepted for event in good),
        lost=sum(event.id not in credited for event in good),
        doubled=sum(credited.get(event.id, 0) > 1 for event in good),
        broken=len(events) - len(good),
    )


async def finish_seconds(conn: Connection, events: Sequence[Event]) -> list[float]:
    """For each good event, the time from its first try until its first credit."""
    query = "SELECT event_id, extract(epoch FROM min(created_at))::float8 FROM credits GROUP BY event_id"
    credited_at: dict[str, float] = dict(await (await conn.execute(query)).fetchall())
    return [
        credited_at[event.id] - min(attempt.at for attempt in event.tries)
        for event in events
        if not event.broken and event.id in credited_at
    ]

"""Asks the payment company what it sent, and adds what we never received.

Meant to run on a schedule, for example every night. Running it again is safe,
because the inbox ignores events it already has.
"""

import httpx

from receiver import inbox
from receiver.inbox import Connection

LOCK = 7201
"""Any fixed number. It names the lock that stops two copies from running at once."""


async def add_missing(conn: Connection, client: httpx.AsyncClient, events_url: str) -> int | None:
    """Returns how many events were missing, or None if another copy is running.

    The lock belongs to the connection, so Postgres releases it if we crash.
    """
    row = await (await conn.execute("SELECT pg_try_advisory_lock(%s)", (LOCK,))).fetchone()
    if row is None or not row[0]:
        return None
    try:
        missing = 0
        after = ""
        while True:
            response = await client.get(events_url, params={"after": after, "limit": 100})
            response.raise_for_status()
            page = response.json()
            for event in page["data"]:
                missing += await inbox.save(conn, event["id"], event["payload"])
                after = event["id"]
            if not page["has_more"]:
                return missing
    finally:
        await conn.execute("SELECT pg_advisory_unlock(%s)", (LOCK,))

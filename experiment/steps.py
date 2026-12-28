"""Kills the process at one named step."""

import asyncio
import contextlib

from experiment.count import Outcome, compare, connect, reset, settle
from experiment.server import SECRET, Server
from payments.provider import Event, send_all

STEP_WORK_SECONDS = 0.05
STEP_GAP_SECONDS = 0.3


async def crash_at_step(database_url: str, approach: str, step: str) -> Outcome:
    """Send 10 events and kill the process at `step` of the 5th.

    Each event is finished before the next one is sent, so the crash hits only one.
    """
    events = [Event(f"evt_{n}", f"cus_{n}", 10, send_at=n * STEP_GAP_SECONDS) for n in range(10)]
    conn = await connect(database_url)
    server = Server(database_url, approach, WORK_SECONDS=str(STEP_WORK_SECONDS), LEASE_SECONDS="1")
    try:
        await reset(conn)
        server.start({"CRASH_AT": step, "CRASH_EVENT": events[4].id})
        await server.ready()
        restarts = asyncio.create_task(server.restart_when_crashed())
        await send_all(events, server.url, SECRET)
        await settle(conn, quiet_seconds=1)
        if restarts.done():
            await restarts
        restarts.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await restarts
        if server.crashes != 1:
            raise RuntimeError(f"expected one crash at '{step}', saw {server.crashes}")
        return await compare(conn, events)
    finally:
        server.kill()
        await conn.close()

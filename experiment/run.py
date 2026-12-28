"""The two crash experiments."""

import asyncio
import contextlib
import random
from collections.abc import Sequence

from experiment.count import Outcome, compare, connect, reset, settle
from experiment.server import SECRET, Server
from payments.provider import Event, create_events, send_all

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


async def crash_at_random(
    database_url: str,
    approach: str,
    seed: int,
    seconds: float = 20,
    per_second: float = 100,
    crashes: int = 5,
    work_seconds: float = 0.2,
) -> tuple[Outcome, Sequence[Event]]:
    """Cut the power `crashes` times while events are coming in."""
    events = create_events(seed, seconds, per_second)
    # One crash at a random moment in each equal part, so there is time to start again.
    rng = random.Random(f"crashes {seed}")
    part = seconds / crashes
    crash_times = [part * (n + rng.uniform(0.4, 0.95)) for n in range(crashes)]

    conn = await connect(database_url)
    server = Server(database_url, approach, WORK_SECONDS=str(work_seconds), LEASE_SECONDS="5")

    async def cut_power() -> None:
        started = asyncio.get_running_loop().time()
        for at in crash_times:
            await asyncio.sleep(started + at - asyncio.get_running_loop().time())
            await asyncio.to_thread(server.power_cut)

    try:
        await reset(conn)
        server.start()
        await server.ready()
        async with asyncio.TaskGroup() as group:
            group.create_task(cut_power())
            group.create_task(send_all(events, server.url, SECRET))
        await settle(conn, quiet_seconds=work_seconds + 1)
        if server.crashes != crashes:
            raise RuntimeError(f"expected {crashes} crashes, saw {server.crashes}")
        return await compare(conn, events), events
    finally:
        server.kill()
        await conn.close()

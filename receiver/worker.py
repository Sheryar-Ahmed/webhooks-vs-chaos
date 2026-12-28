"""Takes events from the inbox and does the work."""

import asyncio
import logging
from typing import Any

from psycopg_pool import AsyncConnectionPool

from receiver import inbox
from receiver.config import Config
from receiver.crash import crash_point
from receiver.faults import work_seconds
from receiver.work import prepare, read_payment, save_credit

log = logging.getLogger(__name__)

IDLE_SECONDS = 0.05
SET_ASIDE_EVERY_SECONDS = 1.0


class TakenOver(Exception):
    """Our time ran out and another worker has the event now."""


async def handle(pool: AsyncConnectionPool[Any], config: Config, claim: inbox.Claim) -> None:
    crash_point("claimed by the worker", claim.event_id)
    try:
        payment = read_payment(claim.event_id, claim.payload)
        await prepare(work_seconds(config.work_seconds))
        # The work and the "done" mark are saved together, or not at all.
        async with pool.connection() as conn, conn.transaction():
            await save_credit(conn, payment)
            if not await inbox.mark_done(conn, claim):
                raise TakenOver
            crash_point("work done, not committed", claim.event_id)
        crash_point("work committed", claim.event_id)
    except TakenOver:
        log.warning("%s was taken over by another worker", claim.event_id)
    except Exception as error:
        log.warning("%s failed on try %d: %r", claim.event_id, claim.attempt, error)
        async with pool.connection() as conn:
            await inbox.retry_later(conn, claim, repr(error))


async def set_aside_loop(pool: AsyncConnectionPool[Any], config: Config) -> None:
    while True:
        async with pool.connection() as conn:
            count = await inbox.set_aside_used_up(conn, config.max_attempts)
        if count:
            log.error("%d events set aside after %d tries", count, config.max_attempts)
        await asyncio.sleep(SET_ASIDE_EVERY_SECONDS)


async def claim_loop(pool: AsyncConnectionPool[Any], config: Config, group: asyncio.TaskGroup) -> None:
    running: set[asyncio.Task[None]] = set()
    while True:
        claims: list[inbox.Claim] = []
        if room := config.concurrency - len(running):
            async with pool.connection() as conn:
                claims = await inbox.claim(conn, room, config.lease_seconds, config.max_attempts)
        for claim in claims:
            task = group.create_task(handle(pool, config, claim))
            running.add(task)
            task.add_done_callback(running.discard)
        if not claims:
            await asyncio.sleep(IDLE_SECONDS)


async def run_worker(config: Config) -> None:
    async with (
        AsyncConnectionPool(config.database_url, min_size=2, max_size=20, open=False) as pool,
        asyncio.TaskGroup() as group,
    ):
        group.create_task(set_aside_loop(pool, config))
        await claim_loop(pool, config, group)

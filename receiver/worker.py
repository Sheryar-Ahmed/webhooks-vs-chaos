"""Takes events from the inbox and does the work."""

import asyncio
import logging
from dataclasses import dataclass
from typing import Any

import httpx
from psycopg_pool import AsyncConnectionPool

from receiver import inbox, subscriptions
from receiver.config import Config
from receiver.crash import crash_point
from receiver.faults import work_seconds
from receiver.receipts import send_receipt
from receiver.work import prepare, read_payment, save_credit

log = logging.getLogger(__name__)

IDLE_SECONDS = 0.05
SET_ASIDE_EVERY_SECONDS = 1.0


class TakenOver(Exception):
    """Our time ran out and another worker has the event now."""


@dataclass(frozen=True)
class Worker:
    pool: AsyncConnectionPool[Any]
    http: httpx.AsyncClient
    config: Config


async def finish(conn: inbox.Connection, claim: inbox.Claim) -> None:
    """Must be in the same transaction as the work, so both are saved or neither is."""
    if not await inbox.mark_done(conn, claim):
        raise TakenOver


async def payment_succeeded(worker: Worker, claim: inbox.Claim) -> None:
    config = worker.config
    payment = read_payment(claim.event_id, claim.payload)
    await prepare(work_seconds(config.work_seconds))
    if config.email_api:
        await send_receipt(worker.http, config.email_api, payment, config.email_with_key)
    async with worker.pool.connection() as conn, conn.transaction():
        await save_credit(conn, payment)
        await finish(conn, claim)
        crash_point("work done, not committed", claim.event_id)


async def subscription_changed(worker: Worker, claim: inbox.Claim) -> None:
    config, data = worker.config, claim.payload["data"]
    save = subscriptions.HANDLERS[config.subscriptions]
    async with worker.pool.connection() as conn, conn.transaction():
        await save(conn, worker.http, config.sender_api, str(data["customer"]), int(data["seats"]))
        await finish(conn, claim)


HANDLERS = {
    "payment.succeeded": payment_succeeded,
    "subscription.changed": subscription_changed,
}


async def handle(worker: Worker, claim: inbox.Claim) -> None:
    crash_point("claimed by the worker", claim.event_id)
    try:
        await HANDLERS[claim.payload["type"]](worker, claim)
        crash_point("work committed", claim.event_id)
    except TakenOver:
        log.warning("%s was taken over by another worker", claim.event_id)
    except Exception as error:
        log.warning("%s failed on try %d: %r", claim.event_id, claim.attempt, error)
        async with worker.pool.connection() as conn:
            await inbox.retry_later(conn, claim, repr(error))


async def set_aside_loop(worker: Worker) -> None:
    config = worker.config
    while True:
        async with worker.pool.connection() as conn:
            count = await inbox.set_aside_used_up(conn, config.max_attempts)
        if count:
            log.error("%d events set aside after %d tries", count, config.max_attempts)
        await asyncio.sleep(SET_ASIDE_EVERY_SECONDS)


async def claim_loop(worker: Worker, group: asyncio.TaskGroup) -> None:
    config = worker.config
    running: set[asyncio.Task[None]] = set()
    while True:
        claims: list[inbox.Claim] = []
        if room := config.concurrency - len(running):
            async with worker.pool.connection() as conn:
                claims = await inbox.claim(conn, room, config.lease_seconds, config.max_attempts)
        for claim in claims:
            task = group.create_task(handle(worker, claim))
            running.add(task)
            task.add_done_callback(running.discard)
        if not claims:
            await asyncio.sleep(IDLE_SECONDS)


async def run_worker(config: Config) -> None:
    async with (
        AsyncConnectionPool(config.database_url, min_size=2, max_size=20, open=False) as pool,
        httpx.AsyncClient(timeout=10) as http,
        asyncio.TaskGroup() as group,
    ):
        worker = Worker(pool, http, config)
        group.create_task(set_aside_loop(worker))
        await claim_loop(worker, group)

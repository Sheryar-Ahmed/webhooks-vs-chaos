"""The webhook endpoint, built four ways."""

import json
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import BackgroundTasks, FastAPI, Request, Response
from psycopg_pool import AsyncConnectionPool

from receiver import inbox
from receiver.config import Config
from receiver.crash import crash_point
from receiver.faults import rejects_everything, work_seconds
from receiver.signature import is_valid
from receiver.work import prepare, read_payment, save_credit

Pool = AsyncConnectionPool[Any]
Handler = Callable[[Pool, Config, BackgroundTasks, str, dict[str, Any]], Awaitable[None]]


async def work_first(
    pool: Pool, config: Config, background: BackgroundTasks, event_id: str, payload: dict[str, Any]
) -> None:
    """Do the work, then answer."""
    payment = read_payment(event_id, payload)
    await prepare(work_seconds(config.work_seconds))
    crash_point("work started, nothing saved", event_id)
    async with pool.connection() as conn:
        await save_credit(conn, payment)
    crash_point("work saved, not answered", event_id)


async def answer_first(
    pool: Pool, config: Config, background: BackgroundTasks, event_id: str, payload: dict[str, Any]
) -> None:
    """Answer, then do the work in the background of the same process."""
    payment = read_payment(event_id, payload)

    async def work() -> None:
        await prepare(work_seconds(config.work_seconds))
        crash_point("answered, work not saved", event_id)
        async with pool.connection() as conn:
            await save_credit(conn, payment)
        crash_point("answered, work saved", event_id)

    crash_point("received, not answered", event_id)
    background.add_task(work)


async def check_first(
    pool: Pool, config: Config, background: BackgroundTasks, event_id: str, payload: dict[str, Any]
) -> None:
    """Like work first, but skip events we have seen before."""
    async with pool.connection() as conn:
        seen = await conn.execute("SELECT 1 FROM seen_events WHERE id = %s", (event_id,))
        if await seen.fetchone():
            return
    payment = read_payment(event_id, payload)
    await prepare(work_seconds(config.work_seconds))
    crash_point("work started, nothing saved", event_id)
    async with pool.connection() as conn:
        await save_credit(conn, payment)
    crash_point("work saved, ID not saved", event_id)
    async with pool.connection() as conn:
        await conn.execute("INSERT INTO seen_events (id) VALUES (%s) ON CONFLICT DO NOTHING", (event_id,))
    crash_point("ID saved, not answered", event_id)


async def inbox_first(
    pool: Pool, config: Config, background: BackgroundTasks, event_id: str, payload: dict[str, Any]
) -> None:
    """Write the event down, then answer. The worker in worker.py does the work."""
    crash_point("received, not in the inbox", event_id)
    async with pool.connection() as conn:
        await inbox.save(conn, event_id, payload)
    # Leaving the block commits. Only now is it safe to say "got it".
    crash_point("in the inbox, not answered", event_id)


HANDLERS: dict[str, Handler] = {
    "work-first": work_first,
    "answer-first": answer_first,
    "check-first": check_first,
    "inbox": inbox_first,
}


def create_app(config: Config) -> FastAPI:
    handle = HANDLERS[config.approach]
    pool: Pool = AsyncConnectionPool(config.database_url, min_size=2, max_size=20, open=False)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with pool:
            yield

    app = FastAPI(lifespan=lifespan)

    @app.post("/webhooks")
    async def receive(request: Request, background: BackgroundTasks) -> Response:
        body = await request.body()
        headers = request.headers
        event_id = headers.get("webhook-id", "")
        if not is_valid(
            config.secret,
            event_id,
            headers.get("webhook-timestamp", ""),
            body,
            headers.get("webhook-signature", ""),
        ):
            return Response(status_code=401)
        if rejects_everything():
            return Response(status_code=401)
        # Any error below becomes a 500, and the sender tries again.
        await handle(pool, config, background, event_id, json.loads(body))
        return Response(status_code=200, background=background)

    @app.get("/health")
    async def health() -> Response:
        return Response(status_code=200)

    return app

"""Wrong order and double emails. Described in docs/order-and-emails.md."""

import asyncio
import random
import time
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict
from typing import Any

from experiment.count import Connection, compare, connect, reset, settle
from experiment.faults import LATE_SECONDS, LEAD_SECONDS, PER_SECOND, SECONDS, SHARE, cause_trouble
from experiment.server import SECRET, Server, serve
from payments.api import create_api, seats_at
from payments.email import create_email_service
from payments.provider import Event, create_changes, create_events, send_all
from receiver.subscriptions import HANDLERS

WORKER_TESTS = ("wrong-order", "emails")
CUSTOMERS = 500


async def send_to_inbox(
    database_url: str,
    conn: Connection,
    events: Sequence[Event],
    start: float,
    fault: str,
    seed: int,
    **settings: str,
) -> float:
    """Runs the inbox until everything is done. Returns the share of late tries."""
    server = Server(database_url, "inbox", LEASE_SECONDS="5", **settings)
    try:
        await reset(conn)
        server.start()
        await server.ready()
        if time.time() > start:
            raise RuntimeError("the receiver took too long to start")
        await asyncio.sleep(start - time.time())
        async with asyncio.TaskGroup() as group:
            group.create_task(cause_trouble(server, fault, seed))
            sending = group.create_task(send_all(events, server.url, SECRET))
        await settle(conn, quiet_seconds=1.5)
        late = sending.result()
        return sum(seconds > LATE_SECONDS for seconds in late) / len(late)
    finally:
        server.kill()


async def wrong_order(database_url: str, conn: Connection, seed: int, way: str) -> dict[str, Any]:
    events = create_changes(seed, SECONDS, CUSTOMERS, changes=3, within=0.1)
    for event in random.Random(f"lost tries {seed}").sample(events, round(len(events) * SHARE)):
        event.lose_first_try = True
    start = time.time() + LEAD_SECONDS
    async with serve(create_api(events, start)) as url:
        late_share = await send_to_inbox(
            database_url, conn, events, start, "none", seed, SUBSCRIPTIONS=way, SENDER_API=url
        )
    saved = dict(await (await conn.execute("SELECT customer, seats FROM subscriptions")).fetchall())
    correct = {event.customer: seats_at(events, event.customer, float("inf")) for event in events}
    wrong = sum(saved.get(customer) != seats for customer, seats in correct.items())
    text = f"{wrong} of {len(correct)} customers wrong"
    return {"wrong": wrong, "customers": len(correct), "late_share": late_share, "text": text}


async def emails(database_url: str, conn: Connection, seed: int, way: str) -> dict[str, Any]:
    events = create_events(seed, SECONDS, PER_SECOND)
    sent: Counter[str] = Counter()
    start = time.time() + LEAD_SECONDS
    async with serve(create_email_service(sent)) as url:
        late_share = await send_to_inbox(
            database_url,
            conn,
            events,
            start,
            "crashes",
            seed,
            EMAIL_API=url,
            EMAIL_WITH_KEY="yes" if way == "with-id" else "no",
        )
    twice = sum(count > 1 for count in sent.values())
    missing = sum(event.id not in sent for event in events)
    outcome = asdict(await compare(conn, events))
    text = (
        f"{twice} receipts sent twice, {missing} missing, "
        f"{outcome['lost']} payments lost, {outcome['doubled']} doubled"
    )
    return {"twice": twice, "missing": missing, "outcome": outcome, "late_share": late_share, "text": text}


async def run_worker_test(database_url: str, test: str, seed: int) -> list[dict[str, Any]]:
    run_one, ways = (
        (wrong_order, tuple(HANDLERS)) if test == "wrong-order" else (emails, ("without-id", "with-id"))
    )
    results = []
    async with await connect(database_url) as conn:
        for way in ways:
            result = await run_one(database_url, conn, seed, way)
            results.append({"approach": way, "fault": test, "seed": seed, **result})
    return results

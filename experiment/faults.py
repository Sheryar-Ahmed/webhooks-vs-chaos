"""The seven faults, and a run without one. Described in docs/faults.md."""

import asyncio
import random
import statistics
import subprocess
import sys
import time
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass

import uvicorn

from experiment.count import Outcome, compare, connect, finish_seconds, reset, settle
from experiment.server import SECRET, Server, free_port
from payments.api import create_api
from payments.provider import RETRY_DELAYS, TIMEOUT_SECONDS, Event, Try, create_events, send_all

APPROACHES = ("work-first", "answer-first", "check-first", "inbox", "inbox-and-compare")
FAULTS = (
    "none",
    "duplicates",
    "lost-answers",
    "crashes",
    "slow-work",
    "long-outage",
    "bad-events",
    "our-own-mistake",
)

SECONDS = 20.0
PER_SECOND = 100.0
WORK_SECONDS = 0.2
SHARE = 0.05
CRASHES = 5
FAULT_START = 5.0
SLOW_FOR = 10.0
OUTAGE_FOR = 12.0
SHORT_RETRY_DELAYS = (0.25, 0.5, 1.0, 2.0, 4.0)
"""The sender gives up after 7.75 seconds, before the outage is over."""
LATE_SECONDS = 0.1
MAX_LATE_SHARE = 0.01
"""A run is thrown away if this share of the tries, or more, started late."""
LEAD_SECONDS = 6.0
"""Time to start the receiver before the first event is sent."""


@dataclass(frozen=True)
class Run:
    approach: str
    fault: str
    seed: int
    outcome: Outcome
    late_share: float
    """Share of tries the sender started more than LATE_SECONDS late."""
    added_by_compare: int | None
    answer_p99: float
    """Of all tries. A try without an answer counts as the full time the sender waits."""
    answer_p99_in_fault: float | None
    """The same, only for tries during the slow period."""
    finish_p99: float
    finish_max: float

    @property
    def valid(self) -> bool:
        return self.late_share < MAX_LATE_SHARE


def p99(values: Sequence[float]) -> float:
    return statistics.quantiles(values, n=100, method="inclusive")[98]


def waited(attempt: Try) -> float:
    return attempt.seconds if attempt.answered else TIMEOUT_SECONDS


def mark_events(events: Sequence[Event], fault: str, seed: int) -> None:
    rng = random.Random(f"{fault} {seed}")
    for event in rng.sample(list(events), round(len(events) * SHARE)):
        match fault:
            case "duplicates":
                event.second_copy_after = rng.uniform(0, 0.05)
            case "lost-answers":
                event.lose_first_answer = True
            case "bad-events":
                event.broken = True


async def cause_trouble(server: Server, fault: str, seed: int) -> None:
    loop = asyncio.get_running_loop()
    started = loop.time()

    async def until(seconds: float) -> None:
        await asyncio.sleep(started + seconds - loop.time())

    if fault == "crashes":
        # One crash at a random moment in each equal part, so there is time to start again.
        rng = random.Random(f"crashes {seed}")
        part = SECONDS / CRASHES
        for n in range(CRASHES):
            await until(part * (n + rng.uniform(0.4, 0.95)))
            await asyncio.to_thread(server.power_cut)
    elif fault == "long-outage":
        await until(FAULT_START)
        await asyncio.to_thread(server.kill)
        await until(FAULT_START + OUTAGE_FOR)
        server.start()


@asynccontextmanager
async def event_list(events: Sequence[Event]) -> AsyncIterator[str]:
    port = free_port()
    config = uvicorn.Config(create_api(events), host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    task = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(0.01)
    try:
        yield f"http://127.0.0.1:{port}/events"
    finally:
        server.should_exit = True
        await task


async def run_compare(server: Server, events: Sequence[Event]) -> int:
    """The nightly job, as its own process."""
    async with event_list(events) as url:
        command = [sys.executable, "-m", "receiver", "compare", url]
        done = await asyncio.to_thread(
            subprocess.run, command, env=server.env, check=True, capture_output=True, text=True, timeout=60
        )
    return int(done.stdout.split()[1])


async def run_fault(database_url: str, approach: str, fault: str, seed: int) -> Run:
    events = create_events(seed, SECONDS, PER_SECOND)
    mark_events(events, fault, seed)
    gives_up_early = fault in ("long-outage", "bad-events", "our-own-mistake")
    start = time.time() + LEAD_SECONDS

    settings = {"WORK_SECONDS": str(WORK_SECONDS), "LEASE_SECONDS": "5"}
    if fault == "slow-work":
        settings["SLOW_BETWEEN"] = f"{start + FAULT_START}:{start + FAULT_START + SLOW_FOR}"
    if fault == "our-own-mistake":
        settings["REJECT_BETWEEN"] = f"{start + FAULT_START}:{start + FAULT_START + OUTAGE_FOR}"
    if fault == "bad-events":
        settings["MAX_ATTEMPTS"] = "4"

    conn = await connect(database_url)
    server = Server(database_url, approach, **settings)
    try:
        await reset(conn)
        server.start()
        await server.ready()
        if time.time() > start:
            raise RuntimeError("the receiver took too long to start")
        await asyncio.sleep(start - time.time())
        async with asyncio.TaskGroup() as group:
            group.create_task(cause_trouble(server, fault, seed))
            delays = SHORT_RETRY_DELAYS if gives_up_early else RETRY_DELAYS
            sending = group.create_task(send_all(events, server.url, SECRET, delays))
        late = sending.result()
        await settle(conn, quiet_seconds=1.5)
        added = None
        if approach == "inbox-and-compare":
            added = await run_compare(server, events)
            await settle(conn, quiet_seconds=1.5)

        tries = [attempt for event in events if not event.broken for attempt in event.tries]
        slow = [t for t in tries if FAULT_START <= t.at - start < FAULT_START + SLOW_FOR]
        finished = await finish_seconds(conn, events)

        return Run(
            approach=approach,
            fault=fault,
            seed=seed,
            outcome=await compare(conn, events),
            late_share=sum(seconds > LATE_SECONDS for seconds in late) / len(late),
            added_by_compare=added,
            answer_p99=p99([waited(t) for t in tries]),
            answer_p99_in_fault=p99([waited(t) for t in slow]) if fault == "slow-work" else None,
            finish_p99=p99(finished),
            finish_max=max(finished),
        )
    finally:
        server.kill()
        await conn.close()

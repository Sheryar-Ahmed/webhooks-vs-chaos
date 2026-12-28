"""A fake payment company. It signs its webhooks, waits a short time for an
answer, and tries again if it does not get one, like a real sender does."""

import asyncio
import json
import random
import time
from collections.abc import Sequence
from dataclasses import dataclass, field

import aiohttp

from receiver.signature import sign

# Real senders spread their retries over hours or days. Here it is about a minute.
RETRY_DELAYS = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 30.0)
TIMEOUT_SECONDS = 2.0
TOO_LARGE = 2**40
"""Does not fit in the amount column, so saving the work fails."""


@dataclass(frozen=True)
class Try:
    at: float
    """Seconds since 1970."""
    seconds: float
    """How long the sender waited."""
    answered: bool


@dataclass
class Event:
    id: str
    customer: str
    amount: int
    send_at: float
    """Seconds after the start."""
    second_copy_after: float | None = None
    """Send the event twice, the second copy this many seconds after the first."""
    lose_first_answer: bool = False
    lose_first_try: bool = False
    """The first try never reaches the receiver."""
    seats: int | None = None
    """If set, this is a changed subscription and not a payment."""
    broken: bool = False
    """The receiver can never process this one."""
    accepted: bool = False
    tries: list[Try] = field(default_factory=list)

    @property
    def body(self) -> bytes:
        if self.seats is not None:
            changed = {"customer": self.customer, "seats": self.seats}
            return json.dumps({"type": "subscription.changed", "data": changed}).encode()
        paid = {"customer": self.customer, "amount": TOO_LARGE if self.broken else self.amount}
        return json.dumps({"type": "payment.succeeded", "data": paid}).encode()


def create_events(seed: int, seconds: float, per_second: float) -> list[Event]:
    """Customers pay at random moments, not evenly spaced."""
    rng = random.Random(seed)
    events: list[Event] = []
    at = rng.expovariate(per_second)
    while at < seconds:
        number = len(events)
        events.append(Event(f"evt_{seed}_{number}", f"cus_{rng.randrange(200)}", rng.randint(5, 200), at))
        at += rng.expovariate(per_second)
    return events


def create_changes(seed: int, seconds: float, customers: int, changes: int, within: float) -> list[Event]:
    """Every customer changes their seats a few times, very quickly after each other."""
    rng = random.Random(f"changes {seed}")
    events: list[Event] = []
    for customer in range(customers):
        first = rng.uniform(0, seconds)
        times = sorted([first, *(first + rng.uniform(0, within) for _ in range(changes - 1))])
        # All different, so saving an old change is always visible.
        for seats, at in zip(rng.sample(range(1, 1000), changes), times, strict=True):
            events.append(Event(f"evt_{seed}_{len(events)}", f"cus_{customer}", 0, at, seats=seats))
    return sorted(events, key=lambda event: event.send_at)


async def deliver_once(client: aiohttp.ClientSession, url: str, secret: str, event: Event) -> bool:
    if event.lose_first_try:
        event.lose_first_try = False
        event.tries.append(Try(time.time(), 0, False))
        return False
    timestamp = int(time.time())
    headers = {
        "content-type": "application/json",
        "webhook-id": event.id,
        "webhook-timestamp": str(timestamp),
        "webhook-signature": sign(secret, event.id, timestamp, event.body),
    }
    at, started = time.time(), time.perf_counter()
    try:
        async with client.post(url, data=event.body, headers=headers) as response:
            answered = response.ok
    except (aiohttp.ClientError, TimeoutError):
        answered = False
    event.tries.append(Try(at, time.perf_counter() - started, answered))
    if answered and event.lose_first_answer:
        event.lose_first_answer = False
        return False
    return answered


async def send_all(
    events: Sequence[Event], url: str, secret: str, retry_delays: Sequence[float] = RETRY_DELAYS
) -> list[float]:
    """Send every event at its time. Stop retrying once it is accepted.

    Returns how many seconds late each try started. If the sender itself cannot
    keep up, its retries drift and the results mean nothing.
    """
    start = time.perf_counter()
    late: list[float] = []

    async def wait_until(at: float) -> None:
        await asyncio.sleep(max(0.0, start + at - time.perf_counter()))
        late.append(time.perf_counter() - start - at)

    async def send(client: aiohttp.ClientSession, event: Event, at: float) -> None:
        await wait_until(at)
        for delay in (*retry_delays, None):
            if await deliver_once(client, url, secret, event):
                event.accepted = True
                return
            if delay is not None:
                await wait_until(time.perf_counter() - start + delay)

    async with (
        aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=TIMEOUT_SECONDS), connector=aiohttp.TCPConnector(limit=0)
        ) as client,
        asyncio.TaskGroup() as group,
    ):
        for event in events:
            group.create_task(send(client, event, event.send_at))
            if event.second_copy_after is not None:
                group.create_task(send(client, event, event.send_at + event.second_copy_after))
    return late

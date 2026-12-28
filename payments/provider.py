"""A fake payment company. It signs its webhooks, waits a short time for an
answer, and tries again if it does not get one, like a real sender does."""

import asyncio
import json
import random
import time
from collections.abc import Sequence
from dataclasses import dataclass, field

import httpx

from receiver.signature import sign

# Real senders spread their retries over hours or days. Here it is about a minute.
RETRY_DELAYS = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 30.0)
TIMEOUT_SECONDS = 2.0


@dataclass
class Event:
    id: str
    customer: str
    amount: int
    send_at: float
    """Seconds after the start."""
    tries: int = 0
    accepted: bool = False
    answer_seconds: list[float] = field(default_factory=list)
    """How long each accepted delivery waited for its answer."""

    @property
    def body(self) -> bytes:
        data = {"customer": self.customer, "amount": self.amount}
        return json.dumps({"type": "payment.succeeded", "data": data}).encode()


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


async def deliver_once(client: httpx.AsyncClient, url: str, secret: str, event: Event) -> bool:
    event.tries += 1
    timestamp = int(time.time())
    headers = {
        "content-type": "application/json",
        "webhook-id": event.id,
        "webhook-timestamp": str(timestamp),
        "webhook-signature": sign(secret, event.id, timestamp, event.body),
    }
    started = time.perf_counter()
    try:
        response = await client.post(url, content=event.body, headers=headers)
    except httpx.HTTPError:
        return False
    if not response.is_success:
        return False
    event.answer_seconds.append(time.perf_counter() - started)
    return True


async def send_all(
    events: Sequence[Event], url: str, secret: str, retry_delays: Sequence[float] = RETRY_DELAYS
) -> None:
    """Send every event at its time. Stop retrying an event once it is accepted."""
    start = time.perf_counter()

    async def send(client: httpx.AsyncClient, event: Event) -> None:
        await asyncio.sleep(max(0.0, event.send_at - (time.perf_counter() - start)))
        for delay in (*retry_delays, None):
            if await deliver_once(client, url, secret, event):
                event.accepted = True
                return
            if delay is not None:
                await asyncio.sleep(delay)

    limits = httpx.Limits(max_connections=None, max_keepalive_connections=100)
    async with (
        httpx.AsyncClient(timeout=TIMEOUT_SECONDS, limits=limits) as client,
        asyncio.TaskGroup() as group,
    ):
        for event in events:
            group.create_task(send(client, event))

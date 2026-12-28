"""The payment company's API: its list of events and its customers."""

import asyncio
import json
import random
import time
from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI

from payments.provider import Event


def seats_at(events: Sequence[Event], customer: str, seconds: float) -> int | None:
    """The customer's seats, `seconds` after the start."""
    changes = [e for e in events if e.customer == customer and e.send_at <= seconds]
    return max(changes, key=lambda event: event.send_at).seats if changes else None


def create_api(events: Sequence[Event], start: float = 0) -> FastAPI:
    """`start` is the time of the first event, as seconds since 1970."""
    app = FastAPI()
    position = {event.id: n for n, event in enumerate(events)}

    @app.get("/events")
    async def list_events(after: str = "", limit: int = 100) -> dict[str, Any]:
        start = position[after] + 1 if after else 0
        page = events[start : start + limit]
        return {
            "data": [{"id": event.id, "payload": json.loads(event.body)} for event in page],
            "has_more": start + limit < len(events),
        }

    @app.get("/customers/{customer}")
    async def get_customer(customer: str) -> dict[str, int | None]:
        seats = seats_at(events, customer, time.time() - start)
        await asyncio.sleep(random.uniform(0.01, 0.1))  # the answer can be old when it arrives
        return {"seats": seats}

    return app

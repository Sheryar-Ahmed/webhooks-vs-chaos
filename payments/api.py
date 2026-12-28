"""The payment company's list of events, as real ones offer through their API."""

import json
from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI

from payments.provider import Event


def create_api(events: Sequence[Event]) -> FastAPI:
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

    return app

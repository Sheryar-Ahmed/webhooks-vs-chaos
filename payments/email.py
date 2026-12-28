"""A fake email service. Like many real ones, it ignores a repeated idempotency key."""

import asyncio
from collections import Counter
from typing import Any

from fastapi import FastAPI, Header

ANSWER_SECONDS = 0.05


def create_email_service(sent: Counter[str]) -> FastAPI:
    """Counts in `sent` how many emails really went out for each payment."""
    app = FastAPI()
    seen: set[str] = set()

    @app.post("/emails")
    async def send(email: dict[str, Any], idempotency_key: str | None = Header(None)) -> dict[str, bool]:
        repeated = idempotency_key is not None and idempotency_key in seen
        if idempotency_key is not None:
            seen.add(idempotency_key)
        if not repeated:
            sent[email["payment"]] += 1
        await asyncio.sleep(ANSWER_SECONDS)
        return {"sent": not repeated}

    return app

"""The work an event asks for. Every approach does exactly the same work."""

import asyncio
from dataclasses import dataclass
from typing import Any

from psycopg import AsyncConnection


@dataclass(frozen=True)
class Payment:
    event_id: str
    customer: str
    amount: int


def read_payment(event_id: str, payload: dict[str, Any]) -> Payment:
    data = payload["data"]
    return Payment(event_id, str(data["customer"]), int(data["amount"]))


async def prepare(seconds: float) -> None:
    """The slow part of the job, such as making an invoice. Here it only waits."""
    await asyncio.sleep(seconds)


async def save_credit(conn: AsyncConnection[Any], payment: Payment) -> None:
    await conn.execute(
        "INSERT INTO credits (event_id, customer, amount) VALUES (%s, %s, %s)",
        (payment.event_id, payment.customer, payment.amount),
    )

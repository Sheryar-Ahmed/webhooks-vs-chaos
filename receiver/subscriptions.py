"""Three ways to handle "this customer changed their subscription".

Senders do not promise the order of events, so an old change can arrive last.
"""

from collections.abc import Awaitable, Callable

import httpx

from receiver.inbox import Connection

Handler = Callable[[Connection, httpx.AsyncClient, str, str, int], Awaitable[None]]


async def current_seats(client: httpx.AsyncClient, sender_api: str, customer: str) -> int:
    response = await client.get(f"{sender_api}/customers/{customer}")
    response.raise_for_status()
    return int(response.json()["seats"])


async def save_seats(conn: Connection, customer: str, seats: int) -> None:
    await conn.execute(
        """
        INSERT INTO subscriptions (customer, seats) VALUES (%s, %s)
        ON CONFLICT (customer) DO UPDATE SET seats = excluded.seats
        """,
        (customer, seats),
    )


async def trust_the_event(
    conn: Connection, client: httpx.AsyncClient, sender_api: str, customer: str, seats: int
) -> None:
    await save_seats(conn, customer, seats)


async def ask_the_sender(
    conn: Connection, client: httpx.AsyncClient, sender_api: str, customer: str, seats: int
) -> None:
    await save_seats(conn, customer, await current_seats(client, sender_api, customer))


async def lock_then_ask(
    conn: Connection, client: httpx.AsyncClient, sender_api: str, customer: str, seats: int
) -> None:
    """The lock comes first. Whoever asks later then also saves later.

    Postgres releases the lock when the transaction ends. The cost: the
    transaction stays open while we wait for the sender's answer.
    """
    await conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (customer,))
    await save_seats(conn, customer, await current_seats(client, sender_api, customer))


HANDLERS: dict[str, Handler] = {
    "trust-the-event": trust_the_event,
    "ask-the-sender": ask_the_sender,
    "lock-then-ask": lock_then_ask,
}

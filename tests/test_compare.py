import httpx

from experiment.count import connect, one_number, reset
from payments.api import create_api
from payments.provider import create_events
from receiver import inbox
from receiver.compare import LOCK, add_missing
from receiver.loop import run

URL = "http://payments/events"


def test_adds_only_what_is_missing(database_url: str) -> None:
    async def main() -> None:
        events = create_events(seed=1, seconds=3, per_second=100)
        assert len(events) > 200  # more than two pages
        transport = httpx.ASGITransport(app=create_api(events))
        async with await connect(database_url) as conn, httpx.AsyncClient(transport=transport) as client:
            await reset(conn)
            for event in events[::2]:
                await inbox.save(conn, event.id, {"already": "here"})
            already = len(events[::2])
            assert await add_missing(conn, client, URL) == len(events) - already
            assert await one_number(conn, "SELECT count(*) FROM inbox") == len(events)
            kept = "SELECT count(*) FROM inbox WHERE payload ? 'already'"
            assert await one_number(conn, kept) == already
            assert await add_missing(conn, client, URL) == 0

    run(main())


def test_two_copies_do_not_run_together(database_url: str) -> None:
    async def main() -> None:
        transport = httpx.ASGITransport(app=create_api([]))
        async with (
            await connect(database_url) as conn,
            await connect(database_url) as other,
            httpx.AsyncClient(transport=transport) as client,
        ):
            await reset(conn)
            await other.execute("SELECT pg_advisory_lock(%s)", (LOCK,))
            assert await add_missing(conn, client, URL) is None
            await other.execute("SELECT pg_advisory_unlock(%s)", (LOCK,))
            assert await add_missing(conn, client, URL) == 0

    run(main())

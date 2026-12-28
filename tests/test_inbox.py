import asyncio
import contextlib

import pytest

from experiment.count import Connection, connect, one_number, reset
from receiver import inbox
from receiver.config import Config
from receiver.loop import run
from receiver.work import read_payment, save_credit
from receiver.worker import run_worker

PAYLOAD: dict[str, object] = {"type": "payment.succeeded", "data": {"customer": "cus_1", "amount": 10}}


class TakenOver(Exception):
    pass


async def finish(conn: Connection, claim: inbox.Claim) -> None:
    """The end of a job, as the worker does it."""
    async with conn.transaction():
        await save_credit(conn, read_payment(claim.event_id, claim.payload))
        if not await inbox.mark_done(conn, claim):
            raise TakenOver


async def credits(conn: Connection) -> int:
    return await one_number(conn, "SELECT count(*) FROM credits")


def test_a_second_copy_changes_nothing(database_url: str) -> None:
    async def main() -> None:
        async with await connect(database_url) as conn:
            await reset(conn)
            await inbox.save(conn, "evt_1", PAYLOAD)
            await inbox.save(conn, "evt_1", PAYLOAD)
            assert await one_number(conn, "SELECT count(*) FROM inbox") == 1

    run(main())


def test_workers_never_claim_the_same_event(database_url: str) -> None:
    async def main() -> None:
        async with await connect(database_url) as conn:
            await reset(conn)
            for n in range(100):
                await inbox.save(conn, f"evt_{n}", PAYLOAD)

        async def worker() -> list[str]:
            async with await connect(database_url) as conn:
                found: list[str] = []
                while claims := await inbox.claim(conn, 3, 30, 8):
                    found += [claim.event_id for claim in claims]
                return found

        found = [event_id for ids in await asyncio.gather(*(worker() for _ in range(5))) for event_id in ids]
        assert len(found) == 100
        assert len(set(found)) == 100

    run(main())


def test_a_slow_worker_cannot_save_after_another_took_over(database_url: str) -> None:
    async def main() -> None:
        async with await connect(database_url) as conn:
            await reset(conn)
            await inbox.save(conn, "evt_1", PAYLOAD)
            [slow] = await inbox.claim(conn, 1, 0.1, 8)
            assert await inbox.claim(conn, 1, 30, 8) == []
            await asyncio.sleep(0.2)
            [second] = await inbox.claim(conn, 1, 30, 8)

            with pytest.raises(TakenOver):
                await finish(conn, slow)
            assert await credits(conn) == 0
            await finish(conn, second)
            with pytest.raises(TakenOver):
                await finish(conn, slow)
            assert await credits(conn) == 1

    run(main())


def test_an_event_that_always_crashes_the_worker_is_set_aside(database_url: str) -> None:
    async def main() -> None:
        async with await connect(database_url) as conn:
            await reset(conn)
            await inbox.save(conn, "evt_1", PAYLOAD)
            for _ in range(3):  # claimed, then the worker dies without a word
                assert len(await inbox.claim(conn, 1, 0.01, 3)) == 1
                await asyncio.sleep(0.05)
            assert await inbox.claim(conn, 1, 0.01, 3) == []
            assert await inbox.set_aside_used_up(conn, 3) == 1

    run(main())


def test_an_event_still_being_worked_on_is_not_set_aside(database_url: str) -> None:
    async def main() -> None:
        async with await connect(database_url) as conn:
            await reset(conn)
            await inbox.save(conn, "evt_1", PAYLOAD)
            [last_try] = await inbox.claim(conn, 1, 30, 1)
            assert await inbox.set_aside_used_up(conn, 1) == 0
            await finish(conn, last_try)

    run(main())


def test_a_bad_event_does_not_stop_the_others(database_url: str) -> None:
    async def main() -> None:
        config = Config(database_url, "", "inbox", 0.0, 30, max_attempts=2, concurrency=5)
        async with await connect(database_url) as conn:
            await reset(conn)
            await inbox.save(conn, "bad", {"type": "payment.succeeded", "data": {}})
            for n in range(20):
                await inbox.save(conn, f"evt_{n}", PAYLOAD)
            worker = asyncio.create_task(run_worker(config))
            async with asyncio.timeout(20):
                while await one_number(conn, "SELECT count(*) FROM inbox WHERE status = 'waiting'"):
                    await asyncio.sleep(0.05)
            worker.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await worker
            assert await credits(conn) == 20
            query = "SELECT count(*) FROM inbox WHERE id = 'bad' AND status = 'set_aside'"
            assert await one_number(conn, query + " AND last_error LIKE '%customer%'") == 1

    run(main())

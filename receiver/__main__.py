"""python -m receiver api <port>
python -m receiver worker
python -m receiver compare <url of the sender's event list>
"""

import logging
import sys

import httpx
import uvicorn
from psycopg import AsyncConnection

from receiver.app import create_app
from receiver.compare import add_missing
from receiver.config import load
from receiver.loop import run
from receiver.worker import run_worker


async def compare(database_url: str, events_url: str) -> None:
    async with (
        await AsyncConnection.connect(database_url, autocommit=True) as conn,
        httpx.AsyncClient(timeout=30) as client,
    ):
        missing = await add_missing(conn, client, events_url)
    print("another copy is running" if missing is None else f"added {missing} missing events")


def main() -> None:
    logging.basicConfig(level=logging.WARNING)
    match sys.argv[1:]:
        case ["api", port]:
            server = uvicorn.Server(
                uvicorn.Config(create_app(load()), host="127.0.0.1", port=int(port), log_level="critical")
            )
            run(server.serve())
        case ["worker"]:
            run(run_worker(load()))
        case ["compare", events_url]:
            run(compare(load().database_url, events_url))
        case _:
            sys.exit(__doc__)


main()

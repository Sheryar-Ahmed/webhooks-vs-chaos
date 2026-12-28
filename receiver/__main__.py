"""python -m receiver api <port>   or   python -m receiver worker"""

import logging
import sys

import uvicorn

from receiver.app import create_app
from receiver.config import load
from receiver.loop import run
from receiver.worker import run_worker


def main() -> None:
    logging.basicConfig(level=logging.WARNING)
    match sys.argv[1:]:
        case ["api", port]:
            server = uvicorn.Server(
                uvicorn.Config(create_app(load()), host="127.0.0.1", port=int(port), log_level="error")
            )
            run(server.serve())
        case ["worker"]:
            run(run_worker(load()))
        case _:
            sys.exit(__doc__)


main()

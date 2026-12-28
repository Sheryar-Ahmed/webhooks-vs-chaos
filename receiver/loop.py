import asyncio
from collections.abc import Coroutine


def run[T](main: Coroutine[object, object, T]) -> T:
    """asyncio.run, with the event loop that psycopg needs on Windows."""
    return asyncio.run(main, loop_factory=asyncio.SelectorEventLoop)

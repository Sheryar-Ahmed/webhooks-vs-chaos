"""Starts the receiver as real processes, kills them, and starts them again."""

import asyncio
import os
import socket
import subprocess
import sys
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import uvicorn
from fastapi import FastAPI

from receiver.crash import CRASHED

SECRET = "only-for-this-experiment"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port: int = sock.getsockname()[1]
        return port


@asynccontextmanager
async def serve(app: FastAPI) -> AsyncIterator[str]:
    """Runs one of the outside services in this process."""
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    task = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(0.01)
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        await task


class Server:
    """One machine running one approach: the endpoint, plus a worker for the inbox."""

    def __init__(self, database_url: str, approach: str, **settings: str) -> None:
        self.port = free_port()
        self.url = f"http://127.0.0.1:{self.port}/webhooks"
        self.crashes = 0
        self.env = {
            **os.environ,
            "DATABASE_URL": database_url,
            "WEBHOOK_SECRET": SECRET,
            "APPROACH": "inbox" if approach == "inbox-and-compare" else approach,
            **settings,
        }
        self.commands = {"api": ["api", str(self.port)]}
        if self.env["APPROACH"] == "inbox":
            self.commands["worker"] = ["worker"]
        self.processes: dict[str, subprocess.Popen[bytes]] = {}

    def start(self, crash: dict[str, str] | None = None) -> None:
        for name in self.commands:
            self._start(name, crash or {})

    def _start(self, name: str, crash: dict[str, str]) -> None:
        self.processes[name] = subprocess.Popen(
            [sys.executable, "-m", "receiver", *self.commands[name]], env={**self.env, **crash}
        )

    async def ready(self, give_up_after: float = 30) -> None:
        deadline = time.monotonic() + give_up_after
        async with httpx.AsyncClient() as client:
            while time.monotonic() < deadline:
                try:
                    if (await client.get(f"http://127.0.0.1:{self.port}/health")).is_success:
                        return
                except httpx.HTTPError:
                    pass
                await asyncio.sleep(0.05)
        raise TimeoutError("the receiver did not start")

    def kill(self) -> None:
        """Like a power cut: every process stops at once, with no time to clean up."""
        for process in self.processes.values():
            process.kill()
        for process in self.processes.values():
            process.wait()

    def power_cut(self) -> None:
        self.kill()
        self.crashes += 1
        self.start()

    async def restart_when_crashed(self) -> None:
        """Starts a process again after it hit its crash point, this time without one."""
        while True:
            for name, process in self.processes.items():
                code = process.poll()
                if code is None:
                    continue
                if code != CRASHED:
                    raise RuntimeError(f"{name} stopped with code {code}, which is not a planned crash")
                self.crashes += 1
                self._start(name, {})
            await asyncio.sleep(0.05)

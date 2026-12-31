"""A stand-in for Ollama, which answers what the test tells it to."""

from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

import pytest
from aiohttp import web

Handler = Callable[[web.Request], Awaitable[web.StreamResponse]]


@pytest.fixture
async def serve() -> AsyncIterator[Callable[[Handler], Awaitable[str]]]:
    runners: list[web.AppRunner] = []

    async def start(handler: Handler) -> str:
        app = web.Application()
        app.router.add_post("/api/chat", handler)
        runner = web.AppRunner(app, shutdown_timeout=0)
        runners.append(runner)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        return f"http://127.0.0.1:{runner.addresses[0][1]}"

    yield start
    for runner in runners:
        await runner.cleanup()


def replies(*contents: str, done_reason: str = "stop") -> tuple[Handler, list[dict[str, Any]]]:
    requests: list[dict[str, Any]] = []

    async def handler(request: web.Request) -> web.Response:
        requests.append(await request.json())
        content = contents[min(len(requests), len(contents)) - 1]
        message = {"role": "assistant", "content": content}
        return web.json_response({"message": message, "done_reason": done_reason})

    return handler, requests

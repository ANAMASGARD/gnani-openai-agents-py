import asyncio

import httpx2
import pytest
from agents import Agent, Runner
from gnani.llm import AsyncGnaniLLMClient

from gnani_openai_agents import GnaniEvonModel


async def test_cancel_pending_runner():
    pending = asyncio.Event()
    stopped = asyncio.Event()

    async def handler(request):
        pending.set()
        try:
            await asyncio.Future()
        finally:
            stopped.set()

    http = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    async with AsyncGnaniLLMClient(api_key="fake", http_client=http) as client:
        agent = Agent(name="test", model=GnaniEvonModel(client=client))
        task = asyncio.create_task(Runner.run(agent, "hello"))
        await pending.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert stopped.is_set() and not client.is_closed()
    assert http.is_closed

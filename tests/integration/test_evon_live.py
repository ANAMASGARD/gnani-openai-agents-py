import asyncio

import pytest
from agents import Agent, ModelSettings, Runner, SQLiteSession, function_tool
from pydantic import BaseModel

from gnani_openai_agents import GnaniEvonModel

pytestmark = pytest.mark.integration
settings = ModelSettings(extra_args={"reasoning_effort": "none"}, max_tokens=256)


async def test_direct_and_runner():
    async with GnaniEvonModel() as model:
        result = await model.client.chat.completions.create(
            model="evon-v3.5",
            messages=[{"role": "user", "content": "What is 3+4? Answer in digits."}],
            reasoning_effort="none",
            max_tokens=64,
        )
        assert "7" in result.choices[0].message.content
        await asyncio.sleep(1.2)
        agent = Agent(name="Tutor", model=model, model_settings=settings)
        result = await Runner.run(agent, "What is the capital of France? Answer in English.")
        assert "paris" in result.final_output.lower()
        assert result.context_wrapper.usage.total_tokens > 0


async def test_stream_and_session():
    async with GnaniEvonModel() as model:
        agent = Agent(name="Clerk", model=model, model_settings=settings)
        session = SQLiteSession("test")
        try:
            result = Runner.run_streamed(
                agent, "Remember the code MANGO. Repeat it.", session=session
            )
            text = "".join(
                [
                    e.data.delta
                    async for e in result.stream_events()
                    if e.type == "raw_response_event"
                    and e.data.type == "response.output_text.delta"
                ]
            )
            assert "MANGO" in text.upper() and text == result.final_output
            assert result.context_wrapper.usage.total_tokens > 0
            await asyncio.sleep(1.2)
            answer = await Runner.run(agent, "What was my code?", session=session)
            assert "MANGO" in answer.final_output.upper()
        finally:
            session.close()


async def test_tool():
    calls = []

    @function_tool
    async def lookup(item: str) -> str:
        """Look up the stock code of an item."""
        calls.append(item)
        await asyncio.sleep(1.2)
        return "KITE739"

    async with GnaniEvonModel() as model:
        agent = Agent(
            name="Clerk",
            model=model,
            model_settings=settings,
            tools=[lookup],
            instructions="Use lookup once, then answer with the exact code from the tool.",
        )
        result = Runner.run_streamed(agent, "Look up the stock code for tea.", max_turns=3)
        async for _ in result.stream_events():
            pass
        assert calls and "KITE739" in result.final_output


async def test_schema():
    class City(BaseModel):
        city: str

    async with GnaniEvonModel() as model:
        agent = Agent(name="Parser", model=model, model_settings=settings, output_type=City)
        result = await Runner.run(agent, "Extract city from 'I visited Mumbai'.")
        assert result.final_output.city.lower() == "mumbai"


async def test_handoff():
    async with GnaniEvonModel() as model:
        expert = Agent(
            name="Expert",
            model=model,
            model_settings=settings,
            instructions="Answer with the single word ORANGE.",
        )
        agent = Agent(
            name="Dispatcher",
            model=model,
            model_settings=settings,
            handoffs=[expert],
            instructions="Always transfer to Expert using the transfer tool.",
        )
        result = await Runner.run(agent, "Please connect me with Expert.", max_turns=3)
        assert result.last_agent is expert and "ORANGE" in result.final_output.upper()

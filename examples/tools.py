"""Stream an Evon answer after calling a local tool."""

import asyncio

from agents import Agent, ModelSettings, RunConfig, Runner, function_tool

from gnani_openai_agents import GnaniEvonModel


@function_tool
def stock_code(item: str) -> str:
    """Return the stock code for an item in the example catalog."""
    return {"tea": "KITE739"}.get(item.lower(), "Unknown")


async def main() -> None:
    async with GnaniEvonModel() as model:
        agent = Agent(
            name="Shop",
            model=model,
            instructions="Look up the stock code once and return the exact result.",
            model_settings=ModelSettings(extra_args={"reasoning_effort": "none"}),
            tools=[stock_code],
        )
        result = Runner.run_streamed(
            agent, "What is the stock code for tea?", run_config=RunConfig(tracing_disabled=True)
        )
        async for event in result.stream_events():
            if (
                event.type == "raw_response_event"
                and event.data.type == "response.output_text.delta"
            ):
                print(event.data.delta, end="", flush=True)
        print()


if __name__ == "__main__":
    asyncio.run(main())

"""Run with GNANI_API_KEY set. Both requests use Evon."""

import asyncio

from agents import Agent, RunConfig, Runner

from gnani_openai_agents import GnaniEvonModel


async def main() -> None:
    async with GnaniEvonModel() as model:
        agent = Agent(name="Guide", model=model)
        config = RunConfig(tracing_disabled=True)
        answer = await Runner.run(agent, "Say hello in Hindi.", run_config=config)
        print(answer.final_output)
        await asyncio.sleep(1.2)
        reply = await model.client.chat.completions.create(
            model="evon-v3.5", messages=[{"role": "user", "content": "Say hello in Tamil."}]
        )
        print(reply.choices[0].message.content)


if __name__ == "__main__":
    asyncio.run(main())

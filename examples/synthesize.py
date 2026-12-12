"""Write 24 kHz mono audio to speech.wav in the current directory."""

import asyncio
import wave

from agents.voice import TTSModelSettings

from gnani_openai_agents import GnaniTTSModel


async def main() -> None:
    model = GnaniTTSModel(transport="sse")
    with wave.open("speech.wav", "wb") as wav:
        wav.setparams((1, 2, 24000, 0, "NONE", ""))
        async for chunk in model.run("Hello from Mumbai.", TTSModelSettings()):
            wav.writeframesraw(chunk)


if __name__ == "__main__":
    asyncio.run(main())

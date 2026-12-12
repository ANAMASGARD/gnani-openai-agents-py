"""Answer a spoken question from a WAV file. Run once per conversation."""

import asyncio
import sys
import wave

import numpy as np
from agents import Agent, ModelSettings, set_tracing_disabled
from agents.voice import (
    AudioInput,
    SingleAgentVoiceWorkflow,
    VoicePipeline,
    VoicePipelineConfig,
    VoiceStreamEventAudio,
)

from gnani_openai_agents import GnaniEvonModel, GnaniVoiceModelProvider


async def main(path: str) -> None:
    set_tracing_disabled(True)
    with wave.open(path) as source:
        if source.getnchannels() != 1 or source.getsampwidth() != 2:
            raise ValueError("Provide mono PCM16 audio")
        samples = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2")
        question = AudioInput(samples, frame_rate=source.getframerate())
    async with GnaniEvonModel() as model:
        agent = Agent(
            name="Guide",
            model=model,
            instructions="Answer in a single short sentence in the speaker's language.",
            model_settings=ModelSettings(extra_args={"reasoning_effort": "none"}),
        )
        pipeline = VoicePipeline(
            workflow=SingleAgentVoiceWorkflow(agent),
            config=VoicePipelineConfig(
                model_provider=GnaniVoiceModelProvider(),
                tracing_disabled=True,
                trace_include_sensitive_data=False,
                trace_include_sensitive_audio_data=False,
            ),
        )
        result = await pipeline.run(question)
        with wave.open("reply.wav", "wb") as out:
            out.setparams((1, 2, 24000, 0, "NONE", ""))
            async for event in result.stream():
                if isinstance(event, VoiceStreamEventAudio) and event.data is not None:
                    out.writeframesraw(event.data.tobytes())


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))

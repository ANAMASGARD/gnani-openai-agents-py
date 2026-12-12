"""Transcribe a mono PCM16 WAV file up to 30 seconds long."""

import asyncio
import sys
import wave

import numpy as np
from agents.voice import AudioInput, STTModelSettings

from gnani_openai_agents import GnaniSTTModel


async def main(path: str) -> None:
    with wave.open(path) as wav:
        if wav.getnchannels() != 1 or wav.getsampwidth() != 2:
            raise ValueError("Provide a mono PCM16 file")
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
        audio = AudioInput(samples, frame_rate=wav.getframerate())
    print(await GnaniSTTModel().transcribe(audio, STTModelSettings()))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))

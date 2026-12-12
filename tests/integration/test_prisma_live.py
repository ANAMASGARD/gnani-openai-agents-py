import asyncio
import io
import wave
from urllib.request import urlopen

import numpy as np
import pytest
from agents.voice import AudioInput, StreamedAudioInput, STTModelSettings

from gnani_openai_agents import GnaniSTTModel

pytestmark = pytest.mark.integration


@pytest.fixture
def recording():
    with urlopen("https://docs.gnani.ai/audio/samples/en-IN.wav", timeout=15) as response:
        with wave.open(io.BytesIO(response.read())) as wav:
            assert wav.getnchannels() == 1 and wav.getsampwidth() == 2
            return AudioInput(
                np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2"),
                frame_rate=wav.getframerate(),
            )


@pytest.mark.parametrize("name", ["prisma-v2.5", "prisma-v3.0"])
async def test_speech(name, recording):
    model = GnaniSTTModel(name, source_sample_rate=recording.frame_rate)
    settings = STTModelSettings()
    text = await model.transcribe(recording, settings)
    assert any(word in text.lower() for word in ("help", "question"))
    await asyncio.sleep(1.2)
    source = StreamedAudioInput()
    await source.add_audio(recording.buffer)
    await source.add_audio(None)
    session = await model.create_session(source, settings)
    turns = [turn async for turn in session.transcribe_turns()]
    assert any(word in " ".join(turns).lower() for word in ("help", "question"))
    assert len(turns) == len(set(turns))

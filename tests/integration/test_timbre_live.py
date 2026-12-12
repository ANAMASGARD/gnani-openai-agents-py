import wave

import numpy as np
import pytest
from agents.voice import TTSModelSettings

from gnani_openai_agents import GnaniTTSModel

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("model", ["timbre-v2.5", "timbre-v3.0"])
@pytest.mark.parametrize("transport", ["rest", "sse", "websocket"])
async def test_timbre(model, transport, tmp_path):
    tts = GnaniTTSModel(model, transport=transport, language="en-IN")
    chunks = [chunk async for chunk in tts.run("Hello from Mumbai, India.", TTSModelSettings())]
    assert chunks and all(len(c) % 2 == 0 for c in chunks)
    data = b"".join(chunks)
    assert not data.startswith(b"RIFF")
    assert 0.5 < len(data) / 48000 < 10
    assert np.std(np.frombuffer(data, dtype="<i2")) > 50
    with wave.open(str(tmp_path / f"{model}-{transport}.wav"), "wb") as f:
        f.setparams((1, 2, 24000, 0, "NONE", ""))
        f.writeframes(data)

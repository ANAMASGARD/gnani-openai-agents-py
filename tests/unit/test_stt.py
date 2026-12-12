import io
import wave

import numpy as np
import pytest
from agents.voice import AudioInput, StreamedAudioInput, STTModelSettings
from gnani.stt import APIError, GnaniSTTClient

from gnani_openai_agents import GnaniSpeechError, GnaniSTTModel
from gnani_openai_agents.audio import frames, wav_bytes


@pytest.mark.parametrize(
    "audio",
    [
        AudioInput(np.ones(0, dtype=np.int16)),
        AudioInput(np.ones(2, dtype=np.int16), channels=2),
        AudioInput(np.ones(2, dtype=np.int16), sample_width=1),
        AudioInput(np.ones(1, dtype=np.float64)),
        AudioInput(np.ones(30 * 24000 + 1, dtype=np.int16)),
        AudioInput(np.array([np.nan], dtype=np.float32)),
    ],
)
def test_reject_audio(audio):
    with pytest.raises(ValueError):
        wav_bytes(audio)


async def test_buffered(monkeypatch):
    def transcribe(self, audio, **kwargs):
        assert kwargs["language_code"] == "indic-auto"
        assert kwargs["keywords"] == ["example"]
        with wave.open(io.BytesIO(audio)) as wav:
            assert wav.getframerate() == 16000
            assert np.frombuffer(wav.readframes(2), dtype="<i2").tolist() == [-32767, 32767]
        return {"transcript": " test "}

    monkeypatch.setattr(GnaniSTTClient, "transcribe_bytes", transcribe)
    audio = AudioInput(np.array([-2, 2], dtype=np.float32), frame_rate=16000)
    settings = STTModelSettings(keywords=["example"])
    model = GnaniSTTModel(api_key="test")
    assert await model.transcribe(audio, settings) == "test"
    with pytest.raises(ValueError, match="v3.0"):
        await GnaniSTTModel("prisma-v2.5", api_key="test").transcribe(audio, settings)


@pytest.mark.parametrize("status", [401, 429, 500, None])
async def test_invalid_response(monkeypatch, status):
    def transcribe(*args, **kwargs):
        if status:
            raise APIError(status, "private")
        return {"unexpected": True}

    monkeypatch.setattr(GnaniSTTClient, "transcribe_bytes", transcribe)
    with pytest.raises(GnaniSpeechError) as err:
        await GnaniSTTModel(api_key="test").transcribe(
            AudioInput(np.ones(2, dtype=np.int16)), STTModelSettings()
        )
    assert "private" not in str(err.value)


@pytest.mark.parametrize("rate", [16000, 24000, 44100])
async def test_frames_preserve_state(rate):
    source = StreamedAudioInput()
    data = (np.sin(np.arange(rate) * 440 * 2 * np.pi / rate) * 10000).astype(np.int16)
    for i in range(0, rate, 317):
        await source.add_audio(data[i : i + 317])
    await source.add_audio(None)
    packets = [frame async for frame in frames(source, rate)]
    assert len(packets) == 32 and all(len(f) == 1024 for f in packets)
    samples = np.frombuffer(b"".join(packets), dtype="<i2")
    reference = np.sin(np.arange(16000) * 440 * 2 * np.pi / 16000) * 10000
    assert np.mean(abs(samples[:16000] - reference)) < 5
    assert not samples[16000:].any()

import asyncio
import io
import wave

import numpy as np
import pytest
from agents.voice import (
    AudioInput,
    STTModel,
    TTSModel,
    VoicePipeline,
    VoicePipelineConfig,
    VoiceStreamEventAudio,
    VoiceWorkflowBase,
)
from gnani.stt import GnaniSTTClient
from gnani.tts import GnaniTTSClient

from gnani_openai_agents import GnaniVoiceModelProvider


def test_provider():
    provider = GnaniVoiceModelProvider(api_key="test", source_sample_rate=44100)
    assert provider.get_stt_model().model_name == "prisma-v3.0"
    assert provider.get_stt_model("prisma-v2.5").source_sample_rate == 44100
    assert provider.get_tts_model().voice == "Arko"
    assert provider.get_tts_model("timbre-v2.5").voice == "Kaveri"
    for get in (provider.get_stt_model, provider.get_tts_model):
        with pytest.raises(ValueError):
            get("unknown")


class Echo(VoiceWorkflowBase):
    async def run(self, transcription):
        yield transcription


class LocalSTT(STTModel):
    model_name = "local"

    async def transcribe(self, input, *args):
        return str(input.buffer[0])

    async def create_session(self, *args):
        raise AssertionError


class LocalTTS(TTSModel):
    model_name = "local"

    async def run(self, text, settings):
        yield np.full(64, int(text), dtype=np.int16).tobytes()


@pytest.mark.parametrize("use_local", ["stt", "tts", None])
async def test_mixed_conversations(monkeypatch, use_local):
    def transcribe(self, data, **kwargs):
        assert use_local != "stt"
        with wave.open(io.BytesIO(data)) as src:
            return {"transcript": str(np.frombuffer(src.readframes(1), dtype="<i2")[0])}

    def synth(self, text, *args, **kwargs):
        assert use_local != "tts"
        return np.full(64, int(text), dtype=np.int16).tobytes()

    monkeypatch.setattr(GnaniSTTClient, "transcribe_bytes", transcribe)
    monkeypatch.setattr(GnaniTTSClient, "synthesize", synth)
    provider = GnaniVoiceModelProvider(api_key="test", transport="rest")

    async def conversation(index):
        pipeline = VoicePipeline(
            workflow=Echo(),
            stt_model=LocalSTT() if use_local == "stt" else None,
            tts_model=LocalTTS() if use_local == "tts" else None,
            config=VoicePipelineConfig(model_provider=provider, tracing_disabled=True),
        )
        result = await pipeline.run(AudioInput(np.full(100, index, dtype=np.int16)))
        audio = [e.data async for e in result.stream() if isinstance(e, VoiceStreamEventAudio)]
        assert np.all(np.concatenate(audio) == index)

    await asyncio.gather(*(conversation(i) for i in range(1, 6)))

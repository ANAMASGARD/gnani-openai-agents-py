"""Use synthetic questions only. Save each answer in pytest's temporary directory."""

import asyncio
import wave

import numpy as np
import pytest
from agents import Agent, ModelSettings
from agents.voice import (
    AudioInput,
    SingleAgentVoiceWorkflow,
    StreamedAudioInput,
    STTModelSettings,
    TTSModelSettings,
    VoicePipeline,
    VoicePipelineConfig,
    VoiceStreamEventAudio,
)

from gnani_openai_agents import GnaniEvonModel, GnaniTTSModel, GnaniVoiceModelProvider

pytestmark = pytest.mark.integration


async def question(language, text):
    model = GnaniTTSModel(language=language, transport="rest")
    data = b"".join([part async for part in model.run(text, TTSModelSettings())])
    await asyncio.sleep(1.2)
    return np.frombuffer(data, dtype="<i2")


class RecordedWorkflow(SingleAgentVoiceWorkflow):
    def __init__(self, agent):
        super().__init__(agent)
        self.turns = []

    async def run(self, transcription):
        # Space calls across STT, Evon and TTS on the test account.
        await asyncio.sleep(1.2)
        reply = "".join([chunk async for chunk in super().run(transcription)])
        self.turns.append((transcription, reply))
        await asyncio.sleep(1.2)
        yield reply


def make_pipeline(model, language):
    agent = Agent(
        name="Tutor",
        model=model,
        instructions="Answer the geography question with one short sentence. "
        + ("Use Hindi in Devanagari." if language == "hi-IN" else "Use English."),
        model_settings=ModelSettings(extra_args={"reasoning_effort": "none"}, max_tokens=128),
    )
    workflow = RecordedWorkflow(agent)
    pipeline = VoicePipeline(
        workflow=workflow,
        config=VoicePipelineConfig(
            model_provider=GnaniVoiceModelProvider(language=language),
            stt_settings=STTModelSettings(language=language),
            tracing_disabled=True,
            trace_include_sensitive_audio_data=False,
            trace_include_sensitive_data=False,
        ),
    )
    return pipeline, workflow


def write_audio(path, data):
    samples = np.frombuffer(data, dtype="<i2")
    assert len(samples) > 12000 and np.std(samples) > 50
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, 24000, 0, "NONE", ""))
        wav.writeframes(data)


@pytest.mark.parametrize(
    ("language", "prompt", "heard", "answer"),
    [
        ("en-IN", "What is the capital of Japan?", "japan", "tokyo"),
        ("hi-IN", "भारत की राजधानी क्या है?", "राजधानी", "दिल्ली"),
    ],
)
async def test_voice(language, prompt, heard, answer, tmp_path):
    source = AudioInput(await question(language, prompt))
    async with GnaniEvonModel() as model:
        pipeline, workflow = make_pipeline(model, language)
        result = await pipeline.run(source)
        data = b"".join(
            [
                e.data.tobytes()
                async for e in result.stream()
                if isinstance(e, VoiceStreamEventAudio) and e.data is not None
            ]
        )
        assert len(workflow.turns) == 1
        request, response = workflow.turns[0]
        assert heard in request.lower() and answer in response.lower()
        write_audio(tmp_path / f"{language}-answer.wav", data)


async def test_two_turn_stream(tmp_path):
    first = await question("en-IN", "What is the capital of Japan?")
    second = await question("en-IN", "What is the capital of France?")
    source = StreamedAudioInput()
    async with GnaniEvonModel() as model:
        pipeline, workflow = make_pipeline(model, "en-IN")
        result = await pipeline.run(source)
        await source.add_audio(first)
        await source.add_audio(np.zeros(48000, dtype=np.int16))
        data = bytearray()
        turns = 0
        async for event in result.stream():
            if isinstance(event, VoiceStreamEventAudio) and event.data is not None:
                data.extend(event.data.tobytes())
            if getattr(event, "event", None) == "turn_ended":
                turns += 1
                write_audio(tmp_path / f"turn-{turns}.wav", data)
                data.clear()
                if turns == 1:
                    await source.add_audio(second)
                    await source.add_audio(None)
        assert turns == len(workflow.turns) == 2
        assert "tokyo" in workflow.turns[0][1].lower()
        assert "paris" in workflow.turns[1][1].lower()

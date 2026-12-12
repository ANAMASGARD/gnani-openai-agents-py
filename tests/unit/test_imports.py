from importlib import import_module
from importlib.metadata import metadata


def test_package_import() -> None:
    package = import_module("gnani_agents")
    assert package.GnaniEvonModel.__module__ == "gnani_agents.llm"
    assert metadata("gnani-agents")["Name"] == "gnani-agents"


def test_agents_sdk_imports() -> None:
    agents = import_module("agents")
    voice = import_module("agents.voice")
    models = import_module("agents.voice.model")
    assert hasattr(agents, "Agent")
    assert hasattr(agents, "OpenAIChatCompletionsModel")
    assert hasattr(voice, "VoicePipeline")
    assert hasattr(models, "STTModel")
    assert hasattr(models, "TTSModel")
    assert hasattr(models, "VoiceModelProvider")
    assert hasattr(models, "StreamedTranscriptionSession")


def test_gnani_sdk_imports() -> None:
    stt = import_module("gnani.stt")
    tts = import_module("gnani.tts")
    llm = import_module("gnani.llm")
    assert hasattr(stt, "GnaniSTTClient")
    assert hasattr(stt, "GnaniSTTStreamClient")
    assert hasattr(tts, "GnaniTTSClient")
    assert hasattr(tts, "GnaniTTSStreamClient")
    assert hasattr(tts, "GnaniTTSRealtimeClient")
    assert hasattr(llm, "AsyncGnaniLLMClient")

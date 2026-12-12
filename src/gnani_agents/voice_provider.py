"""Resolve speech models for an Agents VoicePipeline."""

from agents.voice import VoiceModelProvider

from .config import resolve_key
from .stt import GnaniSTTModel
from .tts import GnaniTTSModel, Transport


class GnaniVoiceModelProvider(VoiceModelProvider):
    """Select speech defaults independently from the agent's language model."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        source_sample_rate: int = 24000,
        transport: Transport = "sse",
        voice: str | None = None,
        language: str = "auto",
        timeout: int = 30,
    ):
        self._key = resolve_key(api_key)
        self.source_sample_rate = source_sample_rate
        self.transport = transport
        self.voice = voice
        self.language = language
        self.timeout = timeout

    def get_stt_model(self, model_name: str | None = None) -> GnaniSTTModel:
        return GnaniSTTModel(
            "prisma-v3.0" if model_name is None else model_name,
            api_key=self._key,
            source_sample_rate=self.source_sample_rate,
            timeout=self.timeout,
        )

    def get_tts_model(self, model_name: str | None = None) -> GnaniTTSModel:
        return GnaniTTSModel(
            "timbre-v3.0" if model_name is None else model_name,
            api_key=self._key,
            transport=self.transport,
            voice=self.voice,
            language=self.language,
            timeout=self.timeout,
        )

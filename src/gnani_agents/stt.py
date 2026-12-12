"""Prisma buffered and streaming recognition."""

import asyncio

from agents.voice import AudioInput, StreamedAudioInput, STTModel, STTModelSettings
from gnani.stt import GnaniSTTClient, GnaniSTTStreamClient

from ._workers import run_rest
from .audio import wav_bytes
from .config import check_timeout, resolve_key
from .exceptions import GnaniSpeechError, speech_error
from .realtime import PrismaSession


class GnaniSTTModel(STTModel):
    """Prisma speech recognition. Streamed samples default to 24 kHz mono."""

    def __init__(
        self,
        model: str = "prisma-v3.0",
        *,
        api_key: str | None = None,
        source_sample_rate: int = 24000,
        timeout: int = 30,
    ):
        if model not in ("prisma-v2.5", "prisma-v3.0"):
            raise ValueError("Unknown Prisma model")
        if not 8000 <= source_sample_rate <= 192000:
            raise ValueError("source_sample_rate must be between 8000 and 192000 Hz")
        check_timeout(timeout)
        self._model = model
        self._key = resolve_key(api_key)
        self.source_sample_rate = source_sample_rate
        self.timeout = timeout

    @property
    def model_name(self) -> str:
        return self._model

    def _language(self, settings: STTModelSettings) -> str:
        if settings.temperature is not None or settings.turn_detection is not None:
            raise ValueError("Prisma does not accept Agents temperature or turn_detection")
        if self._model == "prisma-v2.5":
            if (
                settings.languages
                or settings.keywords
                or settings.language == "indic-auto"
                or settings.prompt
            ):
                raise ValueError("Language detection and context require prisma-v3.0")
            return settings.language or "en-IN"
        return "indic-auto" if settings.languages else settings.language or "indic-auto"

    async def transcribe(
        self,
        input: AudioInput,
        settings: STTModelSettings,
        trace_include_sensitive_data: bool = False,
        trace_include_sensitive_audio_data: bool = False,
    ) -> str:
        audio = wav_bytes(input)
        language = self._language(settings)
        client = GnaniSTTClient(api_key=self._key, timeout=self.timeout)
        try:
            async with asyncio.timeout(self.timeout):
                response = await run_rest(
                    client.transcribe_bytes,
                    audio,
                    language_code=language,
                    model=self._model,
                    language_candidates=settings.languages,
                    keywords=settings.keywords,
                    previous_text=settings.prompt,
                )
        except (ValueError, TimeoutError):
            raise
        except Exception as exc:
            raise speech_error("Prisma", exc) from exc
        if (
            not isinstance(response, dict)
            or response.get("success") is False
            or response.get("truncated")
        ):
            raise GnaniSpeechError("Prisma returned a failed or incomplete transcription")
        text = response.get("transcript", response.get("text"))
        if not isinstance(text, str):
            raise GnaniSpeechError("Prisma returned no transcript field")
        return text.strip()

    async def create_session(
        self,
        input: StreamedAudioInput,
        settings: STTModelSettings,
        trace_include_sensitive_data: bool = False,
        trace_include_sensitive_audio_data: bool = False,
    ) -> PrismaSession:
        if settings.prompt:
            raise ValueError("Use keywords instead of prompt for realtime Prisma")
        client = GnaniSTTStreamClient(
            api_key=self._key,
            language_code=self._language(settings),
            model=self._model,
            sample_rate=16000,
            language_candidates=settings.languages,
            keywords=settings.keywords,
        )
        try:
            async with asyncio.timeout(self.timeout):
                await client.connect()
        except BaseException:
            async with asyncio.timeout(self.timeout):
                await client.close()
            raise
        return PrismaSession(client, input, self.source_sample_rate, self.timeout)

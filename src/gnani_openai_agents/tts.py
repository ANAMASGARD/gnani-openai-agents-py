"""Timbre synthesis with pull-based delivery of mono 24 kHz PCM16."""

import asyncio
import base64
import json
import re
from collections.abc import AsyncGenerator, Iterator
from contextlib import aclosing
from typing import Literal, cast

import httpx2
from agents.voice import TTSModel, TTSModelSettings
from gnani.tts import (
    SPEED_RANGES,
    SUPPORTED_TTS_LANGUAGES,
    AudioConfig,
    GnaniTTSClient,
    GnaniTTSRealtimeClient,
    TTSAudioChunkEvent,
    TTSCompletedEvent,
    TTSStreamEvent,
)

from ._workers import run_rest
from .config import check_timeout, resolve_key
from .exceptions import GnaniSpeechError, speech_error

Transport = Literal["rest", "sse", "websocket"]
_VOICES = {"timbre-v2.5": "Kaveri", "timbre-v3.0": "Arko"}


def split_text(text: str) -> Iterator[str]:
    """Prefer complete sentences and never bisect an inline audio tag."""
    if not text.strip():
        raise ValueError("Provide nonempty text")
    while len(text) > 2048:
        window = text[:2048]
        end = max((m.end() for m in re.finditer(r"[.!?।](?=\s)", window)), default=0)
        if not end:
            end = max((m.end() for m in re.finditer(r"\s", window)), default=2048)
        if window.rfind("<", 0, end) > window.rfind(">", 0, end):
            end = window.rfind("<", 0, end)
        if end == 0:
            raise ValueError("Unclosed or oversized audio tag")
        if text[:end].strip():
            yield text[:end]
        text = text[end:]
    if text.strip():
        yield text


async def _sse(key: str, body: dict[str, object], timeout: int) -> AsyncGenerator[bytes]:
    # Gnani 0.12's sync generator discards the terminal marker, so a truncated
    # response appears successful. Read the documented SSE messages directly.
    async with (
        httpx2.AsyncClient(timeout=timeout) as client,
        client.stream(
            "POST",
            "https://api.vachana.ai/api/v1/tts/sse",
            headers={"X-API-Key-ID": key},
            json=body,
        ) as response,
    ):
        if response.status_code != 200:
            reason = "authentication failed" if response.status_code == 401 else "request failed"
            raise GnaniSpeechError(f"Timbre {reason} (HTTP {response.status_code})")
        async for line in response.aiter_lines():
            if not line.startswith("data:"):
                continue
            try:
                event = json.loads(line[5:])
                if (
                    not isinstance(event, dict)
                    or "error" in event
                    or event.get("status") == "error"
                ):
                    raise GnaniSpeechError("Timbre SSE error")
                if event.get("status") == "streaming_started":
                    continue
                if event.get("audio"):
                    yield base64.b64decode(event["audio"], validate=True)
                elif event.get("is_final") is not True:
                    raise GnaniSpeechError("Missing Timbre audio")
                if event.get("is_final") is True:
                    return
            except (ValueError, TypeError) as exc:
                raise GnaniSpeechError("Invalid Timbre SSE payload") from exc
    raise GnaniSpeechError("Timbre SSE ended before completion")


class GnaniTTSModel(TTSModel):
    """Synthesize ordered PCM chunks. One model can be shared on the same event loop."""

    def __init__(
        self,
        model: str = "timbre-v3.0",
        *,
        api_key: str | None = None,
        voice: str | None = None,
        language: str = "auto",
        transport: Transport = "sse",
        timeout: int = 30,
    ):
        if model not in _VOICES:
            raise ValueError("Unknown Timbre model")
        if transport not in ("sse", "rest", "websocket"):
            raise ValueError("Unknown Timbre transport")
        if language not in SUPPORTED_TTS_LANGUAGES:
            raise ValueError("Unsupported Timbre language")
        check_timeout(timeout)
        self._model = model
        self.voice = voice if voice is not None else _VOICES[model]
        self._check_voice(self.voice)
        self.language = language
        self._key = resolve_key(api_key)
        self.transport = transport
        self.timeout = timeout
        self._slots = asyncio.Semaphore(4)

    @property
    def model_name(self) -> str:
        return self._model

    def _check_voice(self, voice: str) -> None:
        if voice not in GnaniTTSClient.supported_voices(self.model_name):
            raise ValueError(f"Unsupported voice for {self.model_name}")

    async def _synthesize(
        self, text: str, voice: str, speed: float | None
    ) -> AsyncGenerator[bytes]:
        config = AudioConfig(sample_rate=24000, container="raw")
        if self.transport == "sse":
            body: dict[str, object] = dict(
                model=self.model_name,
                voice=voice,
                text=text,
                language=self.language,
                audio_config=config.to_dict(),
            )
            if speed is not None:
                body["speed"] = speed
            async with aclosing(_sse(self._key, body, self.timeout)) as parts:
                async for part in parts:
                    yield part
        elif self.transport == "rest":
            client = GnaniTTSClient(api_key=self._key, timeout=self.timeout)
            yield await run_rest(
                client.synthesize,
                text,
                voice,
                model=self.model_name,
                language=self.language,
                speed=speed,
                audio_config=config,
            )
        else:
            ws = GnaniTTSRealtimeClient(api_key=self._key)
            events = ws.synthesize_events(
                text,
                voice,
                model=self.model_name,
                language=self.language,
                speed=speed,
                audio_config=config,
            )
            async with aclosing(cast(AsyncGenerator[TTSStreamEvent], events)) as stream:
                async for event in stream:
                    if isinstance(event, TTSAudioChunkEvent):
                        yield event.data
                    elif isinstance(event, TTSCompletedEvent):
                        return
            raise GnaniSpeechError("Timbre WebSocket ended before completion")

    async def run(self, text: str, settings: TTSModelSettings) -> AsyncGenerator[bytes]:
        voice = self.voice
        if settings.voice is not None:
            voice = settings.voice["id"] if isinstance(settings.voice, dict) else settings.voice
            self._check_voice(voice)
        speed = settings.speed
        low, high = SPEED_RANGES[self.model_name]
        if speed is not None and (isinstance(speed, bool) or not low <= speed <= high):
            raise ValueError(f"Speed must be between {low} and {high}")
        if self.model_name == "timbre-v2.5" and re.search(r"<[a-z_]+>", text):
            raise ValueError("Audio tags require timbre-v3.0")
        for segment in split_text(text):
            pending = b""
            started = False
            try:
                async with self._slots, aclosing(self._synthesize(segment, voice, speed)) as parts:
                    while True:
                        async with asyncio.timeout(self.timeout):
                            part = await anext(parts, None)
                        if part is None:
                            break
                        data = pending + part
                        if not started and len(data) < 4:
                            pending = data
                            continue
                        if not started and data.startswith((b"RIFF", b"OggS", b"ID3", b"fLaC")):
                            raise GnaniSpeechError("Expected raw PCM16 from Timbre")
                        end = len(data) // 2 * 2
                        pending = data[end:]
                        if end:
                            started = True
                            yield data[:end]
                if pending or not started:
                    raise GnaniSpeechError("Empty or incomplete Timbre PCM16 audio")
            except (GnaniSpeechError, TimeoutError):
                raise
            except Exception as exc:
                raise speech_error("Timbre", exc) from exc

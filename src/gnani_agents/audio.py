"""Conversion at the boundary between Agents audio and Prisma."""

from collections.abc import AsyncIterator

import numpy as np
import soxr  # type: ignore[import-untyped]
from agents.voice import AudioInput, StreamedAudioInput
from numpy.typing import NDArray


def validate(samples: NDArray[np.int16 | np.float32]) -> None:
    if samples.ndim != 1 or not samples.size or samples.dtype not in (np.int16, np.float32):
        raise ValueError("Expected nonempty mono int16 or float32 audio")
    if not np.isfinite(samples).all():
        raise ValueError("Audio must contain finite samples")


def wav_bytes(audio: AudioInput) -> bytes:
    validate(audio.buffer)
    if audio.channels != 1 or audio.sample_width != 2 or audio.frame_rate <= 0:
        raise ValueError("Expected mono PCM16 with a positive sample rate")
    if audio.buffer.size > 30 * audio.frame_rate:
        raise ValueError("Prisma REST accepts up to 30 seconds")
    return audio.to_audio_file()[1].getvalue()


async def frames(source: StreamedAudioInput, rate: int) -> AsyncIterator[bytes]:
    """Produce 512-sample frames, preserving filter state across queue boundaries."""
    converter = soxr.ResampleStream(rate, 16000, 1, dtype="int16") if rate != 16000 else None
    tail = b""
    samples: NDArray[np.int16]
    started = False
    while True:
        chunk = await source.queue.get()
        if chunk is None:
            if not started:
                raise ValueError("Empty audio stream")
            samples = np.empty(0, dtype=np.int16)
        else:
            validate(chunk)
            started = True
            samples = (
                (np.clip(chunk, -1, 1) * 32767).astype(np.int16)
                if chunk.dtype == np.float32
                else chunk.astype(np.int16, copy=False)
            )
        if converter is not None:
            samples = converter.resample_chunk(samples, last=chunk is None)
        data = tail + samples.astype("<i2", copy=False).tobytes()
        end = len(data) // 1024 * 1024
        for start in range(0, end, 1024):
            yield data[start : start + 1024]
        tail = data[end:]
        if chunk is None:
            if tail:
                yield tail.ljust(1024, b"\0")
            return

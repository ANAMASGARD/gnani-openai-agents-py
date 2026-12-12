import asyncio
from contextlib import aclosing

import httpx2
import pytest
from agents.voice import TTSModelSettings
from gnani.tts import GnaniTTSClient, GnaniTTSRealtimeClient, TTSAudioChunkEvent, TTSCompletedEvent

from gnani_openai_agents import GnaniSpeechError, GnaniTTSModel
from gnani_openai_agents.tts import split_text


async def collect(model, text="Hello", **kwargs):
    return b"".join([c async for c in model.run(text, TTSModelSettings(**kwargs))])


async def test_validation():
    for kwargs in (
        {"voice": "Kaveri"},
        {"model": "timbre-v2.5", "voice": "Arko"},
        {"language": "xyz"},
        {"transport": "ftp"},
        {"timeout": 0},
    ):
        with pytest.raises(ValueError):
            GnaniTTSModel(api_key="test", **kwargs)
    model = GnaniTTSModel(api_key="test")
    for settings in ({"speed": 1.3}, {"voice": {"id": "Kaveri"}}, {"speed": float("nan")}):
        with pytest.raises(ValueError):
            await collect(model, **settings)
    with pytest.raises(ValueError):
        await collect(model, "  ")
    with pytest.raises(ValueError):
        await collect(GnaniTTSModel("timbre-v2.5", api_key="test"), "<laugh> test")


async def test_ordered_rest(monkeypatch):
    calls = []

    def synth(self, text, voice, **kwargs):
        assert voice == "Arko"
        config = kwargs["audio_config"]
        assert config.container == "raw" and config.sample_rate == 24000
        calls.append(text)
        return bytes([len(calls)]) * 6

    monkeypatch.setattr(GnaniTTSClient, "synthesize", synth)
    text = "Hello. " + ("नमस्ते " * 330) + "a" * 2098
    audio = await collect(GnaniTTSModel(transport="rest", api_key="test"), text)
    assert "".join(calls) == text and all(len(c) <= 2048 for c in calls)
    assert audio == b"".join(bytes([i + 1]) * 6 for i in range(len(calls)))
    parts = list(split_text("a" * 2045 + "<laugh> hi"))
    assert parts[-1] == "<laugh> hi"


@pytest.mark.parametrize("mode", ["odd", "truncated", "valid", "wav", "empty"])
async def test_websocket(monkeypatch, mode):
    closed = asyncio.Event()

    async def events(*args, **kwargs):
        try:
            if mode != "empty":
                yield TTSAudioChunkEvent(b"RIFF" if mode == "wav" else b"abcde", 0)
                if mode != "odd":
                    yield TTSAudioChunkEvent(b"f", 1)
            if mode != "truncated":
                yield TTSCompletedEvent("id", 2)
        finally:
            closed.set()

    monkeypatch.setattr(GnaniTTSRealtimeClient, "synthesize_events", events)
    model = GnaniTTSModel(api_key="test", transport="websocket")
    if mode == "valid":
        assert await collect(model) == b"abcdef"
    else:
        with pytest.raises(GnaniSpeechError):
            await collect(model)
    assert closed.is_set()


@pytest.mark.parametrize("mode", ["ok", "stop", "cancel", "truncated", "bad", "timeout", "401"])
async def test_sse_cleanup(monkeypatch, mode):
    closed = asyncio.Event()
    waiting = asyncio.Event()

    class Stream(httpx2.AsyncByteStream):
        async def __aiter__(self):
            yield b'data: {"audio":"YWJjZA==","is_final":false}\n\n'
            waiting.set()
            if mode in ("cancel", "timeout"):
                await asyncio.Future()
            elif mode == "bad":
                yield b"data: bad\n\n"
            elif mode != "truncated":
                yield b'data: {"audio":"","is_final":true}\n\n'

        async def aclose(self):
            closed.set()

    def handler(request):
        assert request.headers["x-api-key-id"] == "test"
        assert request.url.path == "/api/v1/tts/sse"
        return httpx2.Response(401 if mode == "401" else 200, stream=Stream())

    client = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    monkeypatch.setattr(httpx2, "AsyncClient", lambda **kwargs: client)
    model = GnaniTTSModel(api_key="test", timeout=0.05 if mode == "timeout" else 5)
    if mode == "ok":
        assert await collect(model) == b"abcd"
    elif mode == "stop":
        async with aclosing(model.run("hi", TTSModelSettings())) as stream:
            assert await anext(stream) == b"abcd"
            await asyncio.sleep(0.01)
            assert not waiting.is_set()
    elif mode == "cancel":
        task = asyncio.create_task(collect(model))
        await waiting.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    else:
        with pytest.raises(TimeoutError if mode == "timeout" else GnaniSpeechError):
            await collect(model)
    assert closed.is_set() and client.is_closed


async def test_rest_cancellation_bounds_running_workers(monkeypatch):
    import threading

    release = threading.Event()
    started = []

    def synth(*args, **kwargs):
        started.append(threading.get_ident())
        release.wait(2)
        return bytes(16)

    monkeypatch.setattr(GnaniTTSClient, "synthesize", synth)
    model = GnaniTTSModel(transport="rest", api_key="test")
    tasks = [asyncio.create_task(collect(model)) for _ in range(8)]
    try:
        async with asyncio.timeout(1):
            while len(started) < 4:
                await asyncio.sleep(0.01)
        for t in tasks[:4]:
            t.cancel()
        await asyncio.sleep(0.05)
        assert len(started) == 4
    finally:
        release.set()
        results = await asyncio.gather(*tasks, return_exceptions=True)
    assert all(isinstance(r, asyncio.CancelledError) for r in results[:4])
    assert results[4:] == [bytes(16)] * 4

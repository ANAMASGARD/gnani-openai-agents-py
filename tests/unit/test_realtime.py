import asyncio

import numpy as np
import pytest
from agents.voice import StreamedAudioInput, STTModelSettings
from gnani.stt import GnaniSTTStreamClient, StreamProcessingEvent, StreamTranscriptEvent

from gnani_openai_agents import GnaniSpeechError, GnaniSTTModel
from gnani_openai_agents.realtime import PrismaSession


class Socket:
    def __init__(self):
        self.closed = 0
        self.sent = []
        self.queue = asyncio.Queue()

    async def send_audio(self, data):
        self.sent.append((asyncio.get_running_loop().time(), data))

    async def events(self):
        while (event := await self.queue.get()) is not None:
            yield event

    async def close(self):
        self.closed += 1


async def test_final_drain():
    socket = Socket()
    source = StreamedAudioInput()
    await source.add_audio(np.ones(300, dtype=np.int16))
    await source.add_audio(None)
    session = PrismaSession(socket, source, 16000, 5)
    await socket.queue.put(StreamProcessingEvent("", {"type": "processing"}))

    async def delayed():
        await asyncio.sleep(2.7)
        for _ in range(2):
            await socket.queue.put(StreamTranscriptEvent("done", 1, "1", "1", 1, "", {}))

    task = asyncio.create_task(delayed())
    assert [t async for t in session.transcribe_turns()] == ["done"]
    await task
    await session.close()
    assert socket.closed == 1
    assert len(socket.sent) == 33 and socket.sent[-1][0] - socket.sent[0][0] >= 1
    assert socket.sent[0][1][600:] == bytes(424)


@pytest.mark.parametrize("mode", ["cancel", "disconnect", "close", "empty"])
async def test_end_session(mode):
    socket = Socket()
    source = StreamedAudioInput()
    session = PrismaSession(socket, source, 24000, 3)
    task = asyncio.create_task(anext(session.transcribe_turns()))
    await asyncio.sleep(0)
    if mode == "cancel":
        task.cancel()
        error = asyncio.CancelledError
    elif mode == "disconnect":
        await socket.queue.put(None)
        error = GnaniSpeechError
    elif mode == "empty":
        await source.add_audio(None)
        error = ValueError
    else:
        await session.close()
        error = StopAsyncIteration
    with pytest.raises(error):
        await task
    assert socket.closed == 1


async def test_cancel_connection(monkeypatch):
    opened = asyncio.Event()
    closed = asyncio.Event()

    async def connect(self):
        opened.set()
        await asyncio.Future()

    async def close(self):
        closed.set()

    monkeypatch.setattr(GnaniSTTStreamClient, "connect", connect)
    monkeypatch.setattr(GnaniSTTStreamClient, "close", close)
    task = asyncio.create_task(
        GnaniSTTModel(api_key="test").create_session(StreamedAudioInput(), STTModelSettings())
    )
    await opened.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert closed.is_set()


async def test_isolated_streams():
    async def converse(i):
        socket = Socket()
        source = StreamedAudioInput()
        session = PrismaSession(socket, source, 24000, 3)
        await source.add_audio(np.full(8192, i * 1000, dtype=np.int16))
        while not socket.sent:
            await asyncio.sleep(0.005)
        await socket.queue.put(StreamTranscriptEvent(str(i), 1, "same-id", "1", 1, "", {}))
        assert await anext(session.transcribe_turns()) == str(i)
        assert abs(np.frombuffer(socket.sent[0][1], dtype="<i2").mean() - i * 1000) < 10
        await session.close()
        assert socket.closed == 1

    await asyncio.gather(converse(1), converse(2))

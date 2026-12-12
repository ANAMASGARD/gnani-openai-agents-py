"""One Prisma socket and one pair of tasks per Agents transcription session."""

import asyncio
from collections.abc import AsyncIterator

from agents.voice import StreamedAudioInput, StreamedTranscriptionSession
from gnani.stt import (
    GnaniSTTStreamClient,
    StreamErrorEvent,
    StreamProcessingEvent,
    StreamTranscriptEvent,
)

from .audio import frames
from .exceptions import GnaniSpeechError, speech_error


class PrismaSession(StreamedTranscriptionSession):
    def __init__(
        self, client: GnaniSTTStreamClient, source: StreamedAudioInput, rate: int, timeout: float
    ):
        self.client = client
        self.source = source
        self.rate = rate
        self.timeout = timeout
        self._turns: asyncio.Queue[str] = asyncio.Queue(maxsize=8)
        self._closed = False
        self._pending = 0
        self._activity = asyncio.Event()
        self._task = asyncio.create_task(self._run())

    async def _send(self) -> None:
        loop = asyncio.get_running_loop()
        due = loop.time()

        async def send(frame: bytes) -> None:
            nonlocal due
            await asyncio.sleep(max(0, due - loop.time()))
            due = loop.time() + 0.032
            async with asyncio.timeout(self.timeout):
                await self.client.send_audio(frame)

        async for frame in frames(self.source, self.rate):
            await send(frame)
        # gnani-vachana 0.12 exposes no commit. Trigger end-of-speech before draining.
        for _ in range(32):
            await send(bytes(1024))

        async with asyncio.timeout(self.timeout):
            while True:
                self._activity.clear()
                if self._pending:
                    await self._activity.wait()
                else:
                    try:
                        await asyncio.wait_for(self._activity.wait(), 1.5)
                    except TimeoutError:
                        return

    async def _receive(self) -> None:
        seen: set[str] = set()
        async for event in self.client.events():
            if isinstance(event, StreamErrorEvent):
                raise GnaniSpeechError("Prisma reported a streaming error")
            if isinstance(event, StreamProcessingEvent):
                if event.raw.get("type") == "processing":
                    self._pending += 1
                self._activity.set()
            if isinstance(event, StreamTranscriptEvent) and event.raw.get("is_final", True):
                key = event.segment_id or event.segment_index
                if key and key in seen:
                    continue
                if key:
                    seen.add(key)
                self._pending = max(0, self._pending - 1)
                if event.text.strip():
                    await self._turns.put(event.text.strip())
                self._activity.set()
        raise GnaniSpeechError("Prisma disconnected unexpectedly")

    async def _run(self) -> None:
        sender = asyncio.create_task(self._send())
        receiver = asyncio.create_task(self._receive())
        try:
            done, _ = await asyncio.wait([sender, receiver], return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        except (ValueError, GnaniSpeechError, TimeoutError):
            raise
        except Exception as exc:
            raise speech_error("Prisma", exc) from exc
        finally:
            sender.cancel()
            receiver.cancel()
            await asyncio.gather(sender, receiver, return_exceptions=True)

    async def transcribe_turns(self) -> AsyncIterator[str]:
        try:
            while not self._closed:
                if self._task.done() and self._turns.empty():
                    self._task.result()
                    return
                turn = asyncio.create_task(self._turns.get())
                try:
                    await asyncio.wait([turn, self._task], return_when=asyncio.FIRST_COMPLETED)
                    if turn.done():
                        yield turn.result()
                finally:
                    turn.cancel()
                    await asyncio.gather(turn, return_exceptions=True)
        finally:
            await self.close()

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._task.cancel()
        await asyncio.gather(self._task, return_exceptions=True)
        async with asyncio.timeout(self.timeout):
            await self.client.close()

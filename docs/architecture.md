# Integration architecture

Phase 1 provides package scaffolding and offline import checks. The adapters below are planned. This project is independently maintained.

## Model boundaries

An application will configure its agent with Evon and supply a `GnaniVoiceModelProvider` to the [Agents voice pipeline](https://openai.github.io/openai-agents-python/voice/pipeline/). The provider's `get_stt_model` and `get_tts_model` will resolve speech models. The workflow between transcription and synthesis remains under application control. See the [voice interfaces](https://github.com/openai/openai-agents-python/blob/main/src/agents/voice/model.py).

| Module | Planned adapter | Gnani client and transport |
| --- | --- | --- |
| `llm.py` | Evon v3.5 via `OpenAIChatCompletionsModel` | [`AsyncGnaniLLMClient`](https://docs.gnani.ai/python-sdk/llm.md) for OpenAI-compatible Chat Completions and streaming |
| `stt.py` | Prisma v2.5 and v3.0 via `STTModel` | [`GnaniSTTClient` for REST and `GnaniSTTStreamClient` for realtime WebSocket](https://docs.gnani.ai/python-sdk/introduction.md) |
| `tts.py` | Timbre v2.5 and v3.0 via `TTSModel` | [`GnaniTTSClient` for REST, `GnaniTTSStreamClient` for SSE and `GnaniTTSRealtimeClient` for realtime WebSocket](https://docs.gnani.ai/python-sdk/introduction.md) |

In the [locked SDKs](../uv.lock), `AsyncGnaniLLMClient` in [gnani-vachana 0.12.0](https://pypi.org/project/gnani-vachana/0.12.0/) subclasses `openai.AsyncOpenAI`, the client type accepted by [openai-agents 0.27.0](https://pypi.org/project/openai-agents/0.27.0/). Phase 2 will pass that client directly to the [Agents Chat Completions model](https://openai.github.io/openai-agents-python/models/). Resolve `GNANI_API_KEY` when constructing the client. Leave authentication, HTTP and stream parsing to the SDK. Test [tool calls](https://docs.gnani.ai/api/LLM/tool-calling.md) and [structured output](https://docs.gnani.ai/api/LLM/structured-outputs.md) against Evon's supported options before exposing them. Reject unsupported combinations explicitly.

## Audio contract for the speech phases

- `STTModel.transcribe` will encode [buffered NumPy input](https://github.com/openai/openai-agents-python/blob/main/src/agents/voice/input.py) as mono WAV at its declared rate. Preserve signed 16-bit samples. Clip normalized float32 samples to [−1, 1] before scaling to PCM16.
- `create_session` will return a `StreamedTranscriptionSession`. Require a known source rate for streamed audio. The buffered input default of 24 kHz is outside Prisma’s realtime rates. Resample continuously to 16 kHz, keeping filter state and partial frames between chunks. Send [1,024-byte mono PCM16 frames](https://docs.gnani.ai/api/STT/stt-websocket.md) and yield completed turns through `transcribe_turns()`.
- `TTSModel.run` will yield raw PCM bytes asynchronously. Request [24 kHz PCM](https://docs.gnani.ai/api/introduction/capability-matrix.md) for default playback. Decode any container before yielding and retain split samples across chunks. The [Agents audio result](https://github.com/openai/openai-agents-python/blob/main/src/agents/voice/result.py) reads signed 16-bit samples.

## Async execution and ownership

Starting in Phase 2, bound requests with timeouts and propagate [task cancellation](https://docs.python.org/3.12/library/asyncio-task.html#task-cancellation). Close owned streams and clients in `finally`, leaving caller-supplied clients open. Translate SDK failures into integration exceptions with the original cause, keeping credentials, transcripts and audio out of logs.

For speech, run [synchronous REST calls](https://docs.gnani.ai/python-sdk/introduction.md) via [`asyncio.to_thread`](https://docs.python.org/3.12/library/asyncio-task.html#asyncio.to_thread). Create, iterate and close the SSE generator in one worker. Use a bounded, thread-safe handoff for chunks and errors. Cancellation must signal the worker, unblock pending writes and allow finite read timeouts to expire before joining it. Cancelling the await alone cannot stop a [running thread](https://docs.python.org/3.12/library/concurrent.futures.html#concurrent.futures.Future.cancel).

Await WebSocket operations directly in `realtime.py`. On failure, cancellation or session close, stop accepting input, cancel and await outstanding send and receive tasks, and close the socket. Make session cleanup safe to repeat.

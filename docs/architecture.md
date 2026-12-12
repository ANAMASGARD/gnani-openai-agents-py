# Integration architecture

## Chat

`GnaniEvonModel` extends the [Agents Chat Completions model](https://openai.github.io/openai-agents-python/models/).
The [Gnani client](https://github.com/Gnani-AI-Mintlify/gnani-vachana/blob/v0.12.0/gnani/llm/client.py)
resolves the endpoint and supplies the Gnani key header. The model accepts an
injected client or owns a client with a 120-second read timeout and zero retries by
default. An application may opt into provider retries or Agents-managed retries.

Two compatibility details are covered by wire-level tests. [Agents 0.27.0](https://github.com/openai/openai-agents-python/blob/v0.27.0/src/agents/models/openai_chatcompletions.py)
passes an omission marker for a normal completion, which bypasses Gnani's
`stream=False` default. We explicitly set it on a copy of the settings. When
Agents disables client retries, the client view passes a string URL to
`with_options` because Gnani 0.12.0 normalizes the URL with string methods.
Streams request usage by default. Caller-supplied settings stay unchanged.

Use local function tools, handoffs and named JSON schemas. [Evon](https://docs.gnani.ai/api/LLM/openai-compatibility.md)
requires exactly one function for required tool choice. Use sessions for history.
OpenAI-hosted tools, Responses-only features and audio generation through Chat
Completions are outside this integration. Setting reasoning effort to none
reduces delay for interactive speech.

## Voice

The [voice interfaces](https://github.com/openai/openai-agents-python/blob/v0.27.0/src/agents/voice/model.py)
resolve STT and TTS separately from the application workflow. Select each model
independently. A workflow owns conversation history and must be scoped to one conversation.

[Buffered inputs](https://github.com/openai/openai-agents-python/blob/v0.27.0/src/agents/voice/input.py)
use the Agents WAV writer. Each streamed session has a separate stateful
resampler, partial frame, socket and bounded output queue. The producer paces
512-sample frames at 16 kHz. At EOF it flushes the filter and pads the last frame.
The [Prisma SDK](https://docs.gnani.ai/api/STT/stt-websocket.md) has no manual commit
method. One second of silence triggers detection. Processing events keep the drain
open until the matching finals arrive or the deadline expires. With no pending work,
a quiet period ends the drain. A late event beyond that window cannot be recovered.
Closing or cancelling skips the normal drain.

Timbre requests 24 kHz mono linear PCM. REST calls share four worker threads.
A cancelled caller stops waiting, but a running synchronous HTTP call can finish
in the background until its network timeout. The SDK WebSocket event iterator
must report completion. The [SSE endpoint](https://docs.gnani.ai/api/TTS/tts-sse.md)
is consumed directly because the SDK hides the distinction between EOF and a
final event. Both streaming transports read on demand. A slow consumer can
close the iterator without waiting for the remainder of the utterance.

The [Agents result dispatcher](https://github.com/openai/openai-agents-python/blob/v0.27.0/src/agents/voice/result.py)
and input queues are owned by the SDK. Drain events continuously, pace microphone
input and close streams on interruption. The package does not bound queues
inside third-party SDKs. Disable both agent and pipeline tracing for private audio.

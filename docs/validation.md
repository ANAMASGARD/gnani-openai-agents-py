# Validation

## Evon

Python 3.12.16, openai-agents 0.27.0, openai 3.68.0 and gnani-vachana 0.12.0.
Five live tests passed against Evon v3.5, covering direct chat, Agents runs,
streamed text and token usage, session recall, tool execution, JSON schema
and handoff. Offline tests separately exercise request shape, retry ownership,
client cleanup, missing credentials and provider failures.

## Prisma

Both Prisma v2.5 and v3.0 passed REST and realtime transcription using
[Gnani's public English clip](https://docs.gnani.ai/audio/samples/en-IN.wav).
The tests check expected words and duplicate segments. Offline coverage includes
24 and 44.1 kHz conversion, delayed final events, empty input and cancellation.

## Timbre

Six live cases passed. Each combination of Timbre v2.5 and v3.0 with REST, SSE
and WebSocket produced non-silent 24 kHz PCM16. A separate local
faster-whisper large-v3-turbo check recognized the expected English phrase
in all six WAVs. Offline tests cover early close, missing terminal events,
timeout, cancellation, sample boundaries and the REST worker limit.

The [0.12.0 SSE helper](https://github.com/Gnani-AI-Mintlify/gnani-vachana/blob/v0.12.0/gnani/tts/client.py)
returned successfully on a mock response ending after a nonfinal chunk.
The adapter uses a pull-based async reader for the [SSE endpoint](https://docs.gnani.ai/api/TTS/tts-sse.md)
so that it can check the terminal marker and close the response on cancellation.
REST and WebSocket synthesis use the SDK.

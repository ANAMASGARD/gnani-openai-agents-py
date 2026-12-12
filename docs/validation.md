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

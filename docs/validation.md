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

## Voice pipeline

A live buffered pipeline answered English and Hindi questions. A continuous
WebSocket session handled two English questions in order. Independent local
Whisper recognition confirmed Tokyo and Delhi for the buffered replies and
Tokyo then Paris for the continuous session. The standalone file example also
answered both languages using synthetic Gnani MCP inputs with automatic language
detection. No microphone or telephony connection was involved.

A separate mixed-provider run paired live Prisma and Evon with local eSpeak NG.
Whisper confirmed the expected answer. Offline tests exercised local replacements
for either voice model, five concurrent buffered conversations, two isolated
realtime sessions and cancellation during an Agents call.

| Component | Commit | Hosted checks |
| --- | --- | --- |
| Evon | 148ef47 | [CI](https://github.com/ANAMASGARD/gnani-openai-agents-py/actions/runs/48958845081) |
| Prisma | 6a45849 | [CI](https://github.com/ANAMASGARD/gnani-openai-agents-py/actions/runs/48959138087) |
| Timbre | f86efa7 | [CI](https://github.com/ANAMASGARD/gnani-openai-agents-py/actions/runs/48959413678) |
| Voice pipeline | e625d52 | [CI](https://github.com/ANAMASGARD/gnani-openai-agents-py/actions/runs/48959747033) |

## Compatibility and release evidence

At e625d52, all 52 offline tests passed from clean wheel installations on Linux
with CPython 3.12, 3.13, 3.14 and 3.15. The locked Python 3.12 run reported
95% statement coverage. The default suite skipped all 16 billable tests.

The tested versions are gnani-vachana 0.12.0, openai-agents 0.27.0,
openai 3.68.0, httpx2 2.18.1, NumPy 2.5.5 and soxr 1.2.0. These direct
minimums were also the latest compatible versions during development.
The two pre-1.0 SDKs stay on their tested minor lines because the integration
depends on their specific client copying, streaming and voice contracts.
CI checks both the declared floors and fresh resolution without the development lock.

Live calls run locally with explicit opt-in. The [release procedure](release.md)
binds the final commit and both file hashes to the workflow run. Check the run
and release record for those values. No pending release is evidence of publication.

## First short-name publication

[CI on cb044bd](https://github.com/ANAMASGARD/gnani-openai-agents-py/actions/runs/48992252021)
built `gnani-agents` 0.1.0. [PyPI publication](https://github.com/ANAMASGARD/gnani-openai-agents-py/actions/runs/48992726199)
used those artifacts. The public wheel and source archive matched the two CI
hashes. The wheel and source installs each passed 52 offline tests. One
prepublication Prisma v2.5 WebSocket result missed the expected words. That
test passed on its unchanged recheck. A clean public wheel installation then
passed all 52 offline and 16 live tests in a single run of each suite.

The original `gnani-openai-agents` 0.1.0 remains installable. Its Python
modules match the new modules byte for byte, under a different import path.
The compatibility build for subsequent versions is checked separately in CI.

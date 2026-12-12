![Gnani × OpenAI Agent SDK](https://raw.githubusercontent.com/ANAMASGARD/gnani-openai-agents-py/main/docs/assets/gnani-agents-banner.png)

# Gnani Agents for Python

Use Evon for text, Prisma for speech recognition and Timbre for synthesis
with the [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/).
Each adapter works independently. A voice conversation can use a single
`GNANI_API_KEY` without an OpenAI account.

This independent MIT-licensed package is unaffiliated with OpenAI and Gnani.

## Installation

Use Python 3.12 or newer.

```sh
python -m pip install gnani-agents
```

Use `from gnani_agents import GnaniEvonModel` for new projects.
Existing projects can keep installing `gnani-openai-agents` and importing
`gnani_openai_agents`. Both names use this repository and the same Gnani APIs.
Starting with 0.1.1, the longer name installs and re-exports the matching
`gnani-agents` version.

## Install from GitHub

Install Git and run the following in a virtual environment.

```sh
python -m pip install "gnani-agents @ git+https://github.com/ANAMASGARD/gnani-openai-agents-py.git"
```

Set `GNANI_API_KEY` in your environment using a key with access to the
[Gnani APIs](https://app.gnani.ai/voice). The examples make billable requests.
Disable tracing in your application if you do not want to send traces to OpenAI.

## Run an agent

```python
import asyncio

from agents import Agent, RunConfig, Runner

from gnani_agents import GnaniEvonModel


async def main():
    async with GnaniEvonModel() as model:
        agent = Agent(name="Guide", model=model)
        result = await Runner.run(
            agent, "Say hello in Kannada.", run_config=RunConfig(tracing_disabled=True)
        )
        print(result.final_output)


asyncio.run(main())
```

Evon uses Chat Completions. For direct OpenAI-style calls, use
`model.client.chat.completions.create(...)` as shown in [evon.py](examples/evon.py).
Supply an `AsyncGnaniLLMClient` via `client=` to manage its lifetime yourself.
Use [tools.py](examples/tools.py) for streamed text and local function calls.
When using sessions or handoffs, explicitly select a model for every agent.

## Build a voice pipeline

```python
from agents import Agent, ModelSettings, set_tracing_disabled
from agents.voice import SingleAgentVoiceWorkflow, VoicePipeline, VoicePipelineConfig

from gnani_agents import GnaniEvonModel, GnaniVoiceModelProvider


async def answer(audio_input):
    set_tracing_disabled(True)
    async with GnaniEvonModel() as model:
        agent = Agent(
            name="Guide",
            model=model,
            instructions="Answer briefly in the speaker's language.",
            model_settings=ModelSettings(extra_args={"reasoning_effort": "none"}),
        )
        pipeline = VoicePipeline(
            workflow=SingleAgentVoiceWorkflow(agent),
            config=VoicePipelineConfig(
                model_provider=GnaniVoiceModelProvider(),
                tracing_disabled=True,
                trace_include_sensitive_data=False,
                trace_include_sensitive_audio_data=False,
            ),
        )
        result = await pipeline.run(audio_input)
        async for event in result.stream():
            if event.type == "voice_stream_event_audio":
                yield event.data
```

Create a workflow per conversation. To use a different speech provider, pass
its model directly as `stt_model` or `tts_model` to `VoicePipeline`. To change the
LLM, pass the desired model to `Agent`. See [voice.py](examples/voice.py) for file I/O.

| Adapter | Models | Transport and defaults |
| --- | --- | --- |
| `GnaniEvonModel` | `evon-v3.5` | Chat Completions and streaming with usage |
| `GnaniSTTModel` | `prisma-v3.0`, `prisma-v2.5` | REST or WebSocket, v3.0 automatic detection by default |
| `GnaniTTSModel` | `timbre-v3.0`, `timbre-v2.5` | `sse` by default, also `rest` or `websocket` |

- **Recognition** accepts mono int16 or normalized float32 samples. Buffered
  `AudioInput` uses its declared rate and accepts up to 30 seconds. Set
  `source_sample_rate` on the provider or model for `StreamedAudioInput`
  (default 24000 Hz). Finish with `await source.add_audio(None)` and drain results.
  V2.5 defaults to en-IN. Set `STTModelSettings(language="hi-IN")` to choose Hindi.
  V3.0 also accepts `languages` and `keywords`.
- **Synthesis** yields raw mono PCM16 at 24 kHz. Set `voice` and `language`
  on the provider or model. V3.0 defaults to Arko, v2.5 to Kaveri.
  Set `TTSModelSettings(speed=1.0)` for normal speed. Use
  `contextlib.aclosing` if you stop consuming the generator early.
- **Troubleshooting** Check key scopes on HTTP 401 or 403 and pace calls on
  [rate limits](https://docs.gnani.ai/api/LLM/limits.md). The adapters never
  switch providers after an error. Evon exposes OpenAI client exceptions.
  Speech failures raise `GnaniSpeechError`, SDK connection errors or timeouts.
  Inspect exceptions locally and avoid logging request bodies.

## Check the project locally

```sh
git clone https://github.com/ANAMASGARD/gnani-openai-agents-py.git
cd gnani-openai-agents-py
uv sync --locked --dev
uv run --locked pytest
```

Tests are offline by default. See [Contributing](CONTRIBUTING.md),
[examples](examples/README.md), [architecture](docs/architecture.md),
[validation](docs/validation.md) and the [roadmap](docs/roadmap.md).

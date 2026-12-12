# Gnani OpenAI Agents Py

An independently maintained Python integration for using Gnani AI models with the
[OpenAI Agents SDK](https://openai.github.io/openai-agents-python/).
This project has no affiliation with or endorsement from OpenAI or Gnani.

**Phase 2 · 0.1.0 (unreleased)** — Evon is available from source. After local setup,
set `GNANI_API_KEY` and run `uv run examples/evon.py` for an agent and a direct chat request.
The example makes two billable requests. There is no PyPI release yet.

## Model support

| Model | Purpose | Interface |
| --- | --- | --- |
| Evon v3.5 | Agent responses | Chat Completions and streaming |
| Prisma v2.5 and v3.0 | Speech recognition | REST and realtime WebSocket |
| Timbre v2.5 and v3.0 | Speech synthesis | REST, SSE and realtime WebSocket |

The adapters will reuse the [Gnani Python SDK](https://docs.gnani.ai/python-sdk/introduction)
and plug into the Agents SDK voice pipeline. See the [architecture](docs/architecture.md)
for client boundaries and the [roadmap](docs/roadmap.md) for implementation order.

## Check the project locally

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run the following.

```sh
git clone https://github.com/ANAMASGARD/gnani-openai-agents-py.git
cd gnani-openai-agents-py
uv python install 3.12
uv sync --locked --dev
uv run --locked python -c "import gnani_openai_agents"
uv run --locked pytest tests/unit -v
```

The tests need no API keys or audio devices. They exercise the SDK with mock responses without sending
audio or prompts to a model. See [Contributing](CONTRIBUTING.md) for build checks.

Licensed under the [MIT License](LICENSE).

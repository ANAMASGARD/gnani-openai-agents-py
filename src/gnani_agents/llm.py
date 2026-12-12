"""Evon using Gnani authentication and Agents' Chat Completions conversion."""

from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import aclosing
from dataclasses import replace
from types import TracebackType
from typing import Self, cast

from agents import ModelSettings, ModelTracing, OpenAIChatCompletionsModel
from agents.agent_output import AgentOutputSchemaBase
from agents.handoffs import Handoff
from agents.items import ModelResponse, TResponseInputItem, TResponseStreamEvent
from agents.tool import Tool
from gnani.llm import AsyncGnaniLLMClient
from openai import AsyncOpenAI
from openai.types.responses.response_prompt_param import ResponsePromptParam

from .config import check_timeout, resolve_key


class _ClientView:
    """Agents only uses these client members, including on caller-owned clients."""

    def __init__(self, client: AsyncGnaniLLMClient):
        self.client = client
        self.base_url = client.base_url
        self.chat = client.chat

    def with_options(self, *, max_retries: int) -> AsyncOpenAI:
        # OpenAI.copy otherwise passes a URL to gnani-vachana 0.12's str.rstrip.
        return self.client.with_options(base_url=str(self.base_url), max_retries=max_retries)


def _settings(settings: ModelSettings, count: int, *, stream: bool) -> ModelSettings:
    if settings.tool_choice == "required" and count != 1:
        raise ValueError("Evon requires exactly one tool for tool_choice='required'")
    extra = dict(settings.extra_args or {})
    fields = {
        "stream",
        "stream_options",
        "audio",
        "modalities",
        "logprobs",
        "top_logprobs",
        "prediction",
        "verbosity",
        "store",
        "metadata",
        "truncation",
        "prompt_cache_retention",
    }
    invalid = fields.intersection(extra) | fields.intersection(
        settings.extra_body if isinstance(settings.extra_body, dict) else {}
    )
    invalid.update(k for k in fields if getattr(settings, k, None) is not None)
    if invalid:
        raise ValueError(f"Unsupported or SDK-managed Evon options: {', '.join(sorted(invalid))}")
    if stream:
        return replace(settings, include_usage=True) if settings.include_usage is None else settings
    # Agents passes openai.omit, which bypasses the Gnani client's setdefault.
    return replace(settings, extra_args={**extra, "stream": False})


class GnaniEvonModel(OpenAIChatCompletionsModel):
    """Evon v3.5 for Agent(model=...). An injected Gnani client stays caller-owned."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        client: AsyncGnaniLLMClient | None = None,
        timeout: float = 120,
        max_retries: int = 0,
    ):
        check_timeout(timeout)
        if max_retries < 0:
            raise ValueError("max_retries must be nonnegative")
        if client is not None and (api_key is not None or timeout != 120 or max_retries):
            raise ValueError("Configure credentials, timeout and retries on the supplied client")
        self._owned = client is None
        self.client = (
            client
            if client is not None
            else AsyncGnaniLLMClient(
                api_key=resolve_key(api_key), timeout=timeout, max_retries=max_retries
            )
        )
        if not isinstance(self.client, AsyncGnaniLLMClient):
            raise TypeError("client must be an AsyncGnaniLLMClient")
        super().__init__(
            model="evon-v3.5",
            openai_client=cast(AsyncOpenAI, _ClientView(self.client)),
            strict_feature_validation=True,
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self, typ: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owned and not self.client.is_closed():
            await self.client.close()

    async def get_response(
        self,
        system_instructions: str | None,
        input: str | list[TResponseInputItem],
        model_settings: ModelSettings,
        tools: list[Tool],
        output_schema: AgentOutputSchemaBase | None,
        handoffs: list[Handoff],
        tracing: ModelTracing,
        previous_response_id: str | None = None,
        conversation_id: str | None = None,
        prompt: ResponsePromptParam | None = None,
    ) -> ModelResponse:
        settings = _settings(model_settings, len(tools) + len(handoffs), stream=False)
        return await super().get_response(
            system_instructions,
            input,
            settings,
            tools,
            output_schema,
            handoffs,
            tracing,
            previous_response_id,
            conversation_id,
            prompt,
        )

    async def stream_response(
        self,
        system_instructions: str | None,
        input: str | list[TResponseInputItem],
        model_settings: ModelSettings,
        tools: list[Tool],
        output_schema: AgentOutputSchemaBase | None,
        handoffs: list[Handoff],
        tracing: ModelTracing,
        previous_response_id: str | None = None,
        conversation_id: str | None = None,
        prompt: ResponsePromptParam | None = None,
    ) -> AsyncIterator[TResponseStreamEvent]:
        settings = _settings(model_settings, len(tools) + len(handoffs), stream=True)
        events = super().stream_response(
            system_instructions,
            input,
            settings,
            tools,
            output_schema,
            handoffs,
            tracing,
            previous_response_id,
            conversation_id,
            prompt,
        )
        async with aclosing(cast(AsyncGenerator[TResponseStreamEvent], events)) as stream:
            async for event in stream:
                yield event

import json

import httpx2
import openai
import pytest
from agents import Agent, ModelRetrySettings, ModelSettings, Runner
from agents.exceptions import ModelBehaviorError
from gnani.llm import AsyncGnaniLLMClient

from gnani_openai_agents import GnaniEvonModel


def client_for(handler):
    return AsyncGnaniLLMClient(
        api_key="fake-key",
        max_retries=2,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )


@pytest.mark.parametrize("stream", [False, True])
async def test_runner_wire_and_usage(stream):
    requests = []

    def respond(request):
        requests.append(request)
        payload = json.loads(request.content)
        assert str(request.url) == "https://api.vachana.ai/v1/chat/completions"
        assert request.headers["x-api-key-id"] == "fake-key"
        assert payload["model"] == "evon-v3.5"
        assert payload["stream"] is stream
        usage = {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5}
        response = {"id": "id", "created": 15, "model": "evon-v3.5", "object": "chat.completion"}
        message = {"role": "assistant", "content": "Hi"}
        choice = {"index": 0, "finish_reason": "stop"}
        if stream:
            assert payload["stream_options"] == {"include_usage": True}
            response["object"] = "chat.completion.chunk"
            chunks = [
                dict(response, choices=[dict(choice, delta=message)]),
                dict(response, choices=[], usage=usage),
            ]
            return httpx2.Response(
                200,
                headers={"content-type": "text/event-stream"},
                text="".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n",
            )
        assert "stream_options" not in payload
        return httpx2.Response(
            200, json=dict(response, choices=[dict(choice, message=message)], usage=usage)
        )

    async with client_for(respond) as client:
        async with GnaniEvonModel(client=client) as model:
            settings = ModelSettings(retry=ModelRetrySettings(max_retries=0))
            agent = Agent(name="bot", model=model, model_settings=settings)
            if stream:
                result = Runner.run_streamed(agent, "Hi")
                async for _ in result.stream_events():
                    pass
            else:
                result = await Runner.run(agent, "Hi")
            assert result.final_output == "Hi"
            assert result.context_wrapper.usage.total_tokens == 5
            assert settings.extra_args is None
            assert len(requests) == 1
        assert not client.is_closed()


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (401, openai.AuthenticationError),
        (429, openai.RateLimitError),
        (500, openai.InternalServerError),
        (408, openai.APITimeoutError),
        (200, ModelBehaviorError),
    ],
)
async def test_no_provider_retry_or_fallback(status, error):
    requests = []

    def respond(request):
        requests.append(request)
        if status == 408:
            raise httpx2.ReadTimeout("test", request=request)
        return httpx2.Response(status, json={"choices": []})

    async with client_for(respond) as client:
        agent = Agent(
            name="test",
            model=GnaniEvonModel(client=client),
            model_settings=ModelSettings(retry=ModelRetrySettings(max_retries=0)),
        )
        with pytest.raises(error):
            await Runner.run(agent, "Hi")
        assert len(requests) == 1


async def test_configuration_and_ownership(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated")
    with pytest.raises(ValueError, match="GNANI_API_KEY"):
        GnaniEvonModel()
    monkeypatch.setenv("GNANI_API_KEY", "gnani")
    async with GnaniEvonModel() as model:
        assert model.client.api_key == "gnani"
        for settings in (
            ModelSettings(verbosity="low"),
            ModelSettings(tool_choice="required"),
            ModelSettings(extra_body={"stream": True}),
        ):
            with pytest.raises(ValueError, match="Evon"):
                await Runner.run(Agent(name="test", model=model, model_settings=settings), "Hi")
    await model.aclose()
    assert model.client.is_closed()

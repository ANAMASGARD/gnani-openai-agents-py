import asyncio
import os

import pytest
from agents import set_tracing_disabled

set_tracing_disabled(True)


def pytest_addoption(parser):
    parser.addoption("--run-live", action="store_true", help="Allow billable Gnani requests")


def pytest_collection_modifyitems(config, items):
    for item in items:
        if item.get_closest_marker("integration"):
            if config.getoption("--run-live"):
                if not os.getenv("GNANI_API_KEY"):
                    raise pytest.UsageError("--run-live requires GNANI_API_KEY")
                item.add_marker(pytest.mark.enable_socket)
                item.add_marker(pytest.mark.timeout(150))
            else:
                item.add_marker(pytest.mark.skip(reason="requires --run-live"))


@pytest.fixture(autouse=True)
async def isolate_credentials(request, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    if request.node.get_closest_marker("integration"):
        await asyncio.sleep(1.2)
    else:
        monkeypatch.delenv("GNANI_API_KEY", raising=False)

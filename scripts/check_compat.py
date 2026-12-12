"""Check the installed distribution pair, independent of the source tree."""

from importlib.metadata import version

import gnani_openai_agents
from gnani_openai_agents.stt import GnaniSTTModel

import gnani_agents

assert version("gnani-openai-agents") == version("gnani-agents")
assert gnani_openai_agents.__all__ == gnani_agents.__all__
assert GnaniSTTModel is gnani_agents.GnaniSTTModel
for name in gnani_agents.__all__:
    assert getattr(gnani_openai_agents, name) is getattr(gnani_agents, name)

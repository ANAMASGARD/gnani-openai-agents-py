"""Build the long-name compatibility distribution from the primary project."""

import json
import subprocess
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build(directory: Path) -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    version = project["version"]
    (directory / "pyproject.toml").write_text(
        f"""[project]
name = "gnani-openai-agents"
version = "{version}"
description = "Compatibility imports for gnani-agents"
requires-python = {json.dumps(project["requires-python"])}
license = "MIT"
license-files = ["LICENSE"]
readme = "README.md"
dependencies = ["gnani-agents=={version}"]

[project.urls]
Repository = {json.dumps(project["urls"]["Repository"])}

[build-system]
requires = ["uv_build>=0.13.8,<0.14.0"]
build-backend = "uv_build"
"""
    )
    (directory / "LICENSE").write_bytes((ROOT / "LICENSE").read_bytes())
    (directory / "README.md").write_text(
        "# Gnani Agents for Python\n\n"
        "Existing applications can keep importing `gnani_openai_agents`. This package "
        "installs the matching version of [gnani-agents](https://pypi.org/project/gnani-agents/). "
        "Use `pip install gnani-agents` and `import gnani_agents` for new projects.\n"
    )
    package = directory / "src/gnani_openai_agents"
    package.mkdir(parents=True)
    (package / "py.typed").touch()
    (package / "__init__.py").write_text(
        "from gnani_agents import *\nfrom gnani_agents import __all__ as __all__\n"
    )
    # Preserve imports such as "from gnani_openai_agents.stt import GnaniSTTModel".
    for module in (ROOT / "src/gnani_agents").glob("*.py"):
        if not module.stem.startswith("_"):
            (package / module.name).write_text(f"from gnani_agents.{module.stem} import *\n")
    subprocess.run(["uv", "build", directory, "--out-dir", ROOT / "dist"], check=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        build(Path(temp))

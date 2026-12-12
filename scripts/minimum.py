"""Emit pip constraints for the direct runtime dependency floors."""

import tomllib
from pathlib import Path

project = tomllib.loads((Path(__file__).resolve().parents[1] / "pyproject.toml").read_text())
for dependency in project["project"]["dependencies"]:
    package, versions = dependency.split(">=")
    print(f"{package.split('[')[0]}=={versions.split(',')[0]}")

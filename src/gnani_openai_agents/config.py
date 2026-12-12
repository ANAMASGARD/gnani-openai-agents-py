"""Shared configuration. Importing the package never reads credentials."""

import math
import os


def resolve_key(api_key: str | None) -> str:
    value = os.getenv("GNANI_API_KEY", "") if api_key is None else api_key
    if not value.strip():
        raise ValueError("Pass api_key or set GNANI_API_KEY")
    return value.strip()


def check_timeout(timeout: float) -> None:
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout must be finite and positive")

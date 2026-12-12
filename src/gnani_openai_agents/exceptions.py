"""Speech failures keep the SDK exception as their cause."""


class GnaniSpeechError(RuntimeError):
    """The service failed or returned an invalid response."""


def speech_error(service: str, exc: Exception) -> GnaniSpeechError:
    status = getattr(exc, "status_code", None)
    reason = "authentication failed" if status == 401 else "request failed"
    detail = f"HTTP {status}" if status else type(exc).__name__
    return GnaniSpeechError(f"{service} {reason} ({detail})")

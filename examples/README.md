# Examples

Set `GNANI_API_KEY` and run `uv run examples/evon.py` for two billable requests through
the Agents runner and the OpenAI-compatible chat client. Use an async context manager
to close the model. If you supply a client, close it yourself.

Run `uv run examples/transcribe.py clip.wav` for Prisma v3.0 automatic language
detection. Supply only audio you have permission to send to Gnani.

Run `uv run examples/synthesize.py` to write `speech.wav` using Timbre v3.0.
Choose `rest`, `sse` or `websocket` on the model to change the transport.

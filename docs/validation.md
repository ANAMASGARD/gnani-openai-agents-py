# Validation

## Evon

Python 3.12.16, openai-agents 0.27.0, openai 3.68.0 and gnani-vachana 0.12.0.
Five live tests passed against Evon v3.5, covering direct chat, Agents runs,
streamed text and token usage, session recall, tool execution, JSON schema
and handoff. Offline tests separately exercise request shape, retry ownership,
client cleanup, missing credentials and provider failures.

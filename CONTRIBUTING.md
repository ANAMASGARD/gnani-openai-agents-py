# Contributing

Follow the [local setup](README.md#check-the-project-locally) with Python 3.12.
Use `uv add` for runtime dependencies and `uv add --dev` for development tools.
Commit changes to `pyproject.toml` and `uv.lock` together.

## Before submitting a change

```sh
uv sync --locked --dev
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked mypy src
uv run --locked pytest tests/unit -v
uv build
uv run --locked python scripts/build_compat.py
uv run --locked twine check dist/*
uv run --isolated --no-project --python 3.12 --with dist/gnani_agents-*.whl \
  --with dist/gnani_openai_agents-*.whl python -I scripts/check_compat.py
```

Keep unit tests offline. Put future live tests in `tests/integration/` and mark them
with `@pytest.mark.integration`. Keep credentials in your local environment.
Never commit keys, private recordings, or transcripts.

Keep pull requests focused. Describe the behavior, include relevant tests, and
sign off commits with `git commit -s`.

Run authenticated tests with `uv run pytest --run-live -m integration tests/integration`.
These use the environment's `GNANI_API_KEY` and incur usage. Run them serially.
The default test configuration blocks network sockets and skips live tests.

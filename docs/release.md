# Release procedure

1. Confirm the package name, version and changelog. Configure a
   [PyPI trusted publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)
   for `ANAMASGARD/gnani-openai-agents-py`, workflow `publish.yml`, environment
   `pypi` and project `gnani-openai-agents`. Require a deployment review and allow
   only the `main` branch in that environment.
2. Wait for a successful push CI run on the exact release commit. Download
   `dist-<full commit SHA>` from that run. Keep the two files unchanged.
3. Install the wheel in a clean environment outside the checkout, run
   `uv pip check` and install pytest, pytest-asyncio, pytest-timeout and pytest-socket.
   Run `python -I -m pytest /path/to/repo/tests/unit` and then
   `python -I -m pytest --run-live -m integration /path/to/repo/tests/integration`
   with only the required Gnani credential available. Use a single process.
   Independently check the temporary WAV outputs for intelligibility and correct
   answers. Repeat the offline tests using a separate source distribution install.
4. Stop on failed, blocked or skipped acceptance cases. Compute SHA-256 for both
   distributions. Dispatch `publish.yml` from that same `main` revision with the CI
   run ID and both hashes. Verify the evidence before approving deployment.
   The publishing job downloads and verifies those files and uses PyPI OIDC.
5. Check PyPI file hashes, install the pinned version in a fresh environment,
   rerun consumer checks and create the matching Git tag and release with the
   tested commit, artifact hashes, CI links and acceptance results.

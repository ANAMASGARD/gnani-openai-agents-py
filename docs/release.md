# Release procedure

The primary project is `gnani-agents`. Increase its version in `pyproject.toml`
and refresh `uv.lock` once per release. CI also builds a compatibility package
with the same version and an exact dependency on the primary package. The
existing 0.1.0 releases remain independent and immutable. Never republish them.
A push runs tests. Only the approved release workflow uploads both packages.

1. Confirm the package name, version and changelog. Configure a
   [PyPI trusted publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)
   for `ANAMASGARD/gnani-openai-agents-py`, workflow `publish.yml`, environment
   `pypi` and both projects `gnani-agents` and `gnani-openai-agents`. Require a
   deployment review and allow only the `main` branch in that environment.
2. Wait for a successful push CI run on the exact release commit. Download
   `dist-<full commit SHA>` from that run. Keep all four files unchanged.
3. Install both wheels together in a clean environment outside the checkout, run
   `uv pip check` and install pytest, pytest-asyncio, pytest-timeout and pytest-socket.
   Run `python -I /path/to/repo/scripts/check_compat.py`,
   `python -I -m pytest /path/to/repo/tests/unit` and then
   `python -I -m pytest --run-live -m integration /path/to/repo/tests/integration`
   with only the required Gnani credential available. Use a single process.
   Independently check the temporary WAV outputs for intelligibility and correct
   answers. Repeat the offline tests using an install of both source distributions.
4. Stop on failed, blocked or skipped acceptance cases. Compute SHA-256 for all
   four files. Dispatch `publish.yml` from that same `main` revision with the CI
   run ID and all four hashes. Verify the evidence before approving deployment.
   The publishing job downloads and verifies those files and uses PyPI OIDC.
5. Check PyPI file hashes for both names, install each pinned version in a fresh environment,
   rerun consumer checks and create the matching Git tag and release with the
   tested commit, artifact hashes, CI links and acceptance results.

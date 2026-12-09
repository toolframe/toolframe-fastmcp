# CI and release setup

## Run the same package validation locally

Use Git, uv 0.12.8, Python 3.14.7, and network access to PyPI. From this repository:

```sh
uv run --isolated --no-project --python 3.14.7 python scripts/ci.py \
  --output-dir "$(mktemp -d "${TMPDIR:-/tmp}/toolframe-fastmcp-result.XXXXXX")"
```

The script prints the result directory, which must be absent or empty.
It copies this checkout, including tracked edits and non-ignored files, into a
temporary workspace and creates fresh test and runtime environments.

1. Build the provider sdist and its wheel with `uv build --no-sources`.
   Read the SDK range from the built wheel, resolve the newest compatible
   stable, non-yanked SDK on PyPI, and verify the downloaded wheel's SHA-256.
2. Install the candidate, selected SDK and the locked development dependencies.
   Run `uv pip check`, `ruff check src tests scripts` and the full pytest suite.
3. `twine==7.0.0 check --strict` for both provider distributions and byte-for-byte
   preservation of their `LICENSE` and `NOTICE` files.
4. A fresh installation of the provider wheel and selected SDK wheel, resolving
   all runtime dependencies normally, followed by `uv pip check`.
5. `python -I` outside the source tree to verify installed module paths and
   versions, load the `toolframe.plugins` entry point, exercise cryptography's
   native encryption/decryption, and connect a real FastMCP client to the
   installed provider's private HTTP listener.

Successful runs export the provider wheel and sdist under `dist/`, plus
`pytest.xml`, `wheel-smoke.json` and `validation.json`. The `sdk-selection/`
directory contains the selected SDK wheel, exact constraints and
`selection.json` with versions, PyPI URLs and SHA-256 hashes. PyPI publication
uses the files in `dist/`.
Twine 7.0.0 is required for the current build backend's metadata 2.5 output;
[Twine's changelog](https://twine.readthedocs.io/en/stable/changelog.html#twine-7-0-0-2026-07-27)
documents that compatibility fix.

## Workflows

| File | Trigger and behavior |
| --- | --- |
| `.github/workflows/ci.yml` | Push to `main`, pull request, or manual run; calls the shared validation workflow. New CI runs supersede older runs for the same ref. |
| `.github/workflows/validate.yml` | Ubuntu 24.04 builds the candidate, selects the PyPI SDK, runs the full suite, then uploads the wheels and evidence for seven days. The macOS 15 ARM64 consumer installs those exact wheels, checks native cryptography, connects a live FastMCP HTTP client, and exercises workspace cleanup with symlinks, `lsof` and a live child process. Both jobs use Python 3.14.7 and uv 0.12.8. |
| `.github/workflows/publish.yml` | Manually selecting a matching version tag runs release validation. After the Linux and macOS checks pass, the publish job uploads the distributions from that run's Ubuntu artifact. |

The `code-quality` job runs the pinned Ruff lint and format hooks on pull
requests and pushes to `main`. Manual package and release validation run their
own lint check.

Actions are pinned to full commit IDs with version comments. Default permissions
are `contents: read`; only the publishing job receives `id-token: write`.
There is no PR upload or `pull_request_target` execution. The reusable workflow
has no concurrency group, so it cannot cancel its caller. Publishing uses a
separate non-cancelling concurrency group for each tag and target.

The latest SDK compatibility job reuses the selection from package validation.
The minimum job resolves the SDK floor in the project's dependency range.
Standalone compatibility runs resolve the applicable endpoint independently.
The weekly run checks the latest release.

Runner labels and architectures follow the
[official GitHub runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).
Python and uv setup follow the
[official uv Actions guide](https://docs.astral.sh/uv/guides/integration/github/).

## Publication

See [releasing](releasing.md) for dependency order,
Trusted Publisher bindings, version tags and consumer installation checks.

## Platform and integration limits

This is package CI on Linux and Apple Silicon macOS. It does not establish
support for the complete Toolframe application on Linux or Windows. The current
native Intel wheel preparation remains `scripts/build-macos-intel.py`: Core's
native launcher build requires this separately published cryptography companion
and embeds only its download URL and SHA-256. See
[the native wheel instructions](macos-intel.md).

The provider's normal PyPI release is a pure-Python wheel plus sdist. Its native
cryptography companion belongs in the matching Core GitHub Release; it must not be
uploaded as a `toolframe-fastmcp` distribution. This package workflow does not
add a duplicate native build/release route. Python-only installation on Intel
may still require compiling cryptography and its native dependencies.

The existing gateway and Codex probes require a running disposable application,
the sibling Core launcher and its complete wheelhouse, and, for the Codex probe,
the installed client. They are separate integration acceptance work. This CI
does not execute those probes or the desktop Codex integration. Its HTTP smoke
connects directly to the provider, not through the Core gateway. Physical Intel,
macOS 12, signing, and notarization remain separate release checks.

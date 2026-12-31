# Defilade Agent ModKit

[![Version](https://img.shields.io/badge/version-0.9.4-blue)](CHANGELOG.md)
[![Python tests](https://github.com/veseliykit/Defilade-Agent-ModKit/actions/workflows/tests.yml/badge.svg)](https://github.com/veseliykit/Defilade-Agent-ModKit/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
[![License](https://img.shields.io/badge/license-attribution-lightgrey)](LICENSE)

ModKit is a local command-line toolkit for Defilade mod authors and coding agents. Inspect a mod, find the code behind a behaviour, validate assets and run repeatable offline checks. The core works with Python 3.10+ and the standard library. Game integration uses the full Windows game and DefiladeSE.

[Installation](#installation) · [Command reference](docs/CLI.md) · [Agent playbook](AGENTS.md) · [Release notes](CHANGELOG.md)

[Download 0.9.4](https://github.com/veseliykit/Defilade-Agent-ModKit/releases/tag/v0.9.4) · [Nexus Mods listing](https://www.nexusmods.com/defilade/mods/209)

## Project at a glance

The core runs locally without a subscription, API key or cloud account. You can run commands yourself or give the same project rules to an agent such as Codex or Claude Code.

| Task | Where to start |
| --- | --- |
| Check a package before shipping | [Project configuration](docs/DEFILADE.md) and [asset validation](docs/PIPELINES.md) |
| Find callers and dependencies after a change | [Project maps](docs/TOOLKIT-0.9.md) and [impact analysis](docs/IMPACT.md) |
| Prepare meshes and inspect motion | [Blender automation](docs/BLENDER.md) |
| Test a mod in Defilade | [Runtime setup](docs/GODOT.md) and [scenario suites](docs/TOOLKIT-0.9.3.md) |
| Check performance in the game | [Frame samples and matched runs](docs/LIVE.md) |
| Give an agent a repeatable task | [Agent playbook](AGENTS.md) and [focused reviews](docs/REVIEW.md) |

## Quick start

From the extracted source folder, try these read-only commands in PowerShell.

```powershell
python -B -m modkit --help
python -B -m modkit asset inspect static.glb --root examples --brief --no-measure
```

The example contains 36 triangles, 72 vertices and three materials. For a project of your own, create a separate working folder and point the index at a trusted copy of the mod.

```powershell
$root = "workspaces/lab"
New-Item -ItemType Directory -Force $root | Out-Null
python -B -m modkit index --source "$PWD/examples" --root $root --brief
python -B -m modkit project map table.glb --root $root --brief
```

## What ships in 0.9.4

- Blender previews accept literal folder names containing braces or a hash sign.
- [Project map and engine knowledge](docs/TOOLKIT-0.9.md) locate callers, record versioned observations and flag stale evidence.
- [Offline scenario suites](docs/TOOLKIT-0.9.3.md) share a match between compatible checks. Select cases by changed file or replay observations offline.
- [Infantry AI](docs/AI.md) and [Blender authoring](docs/INFANTRY.md) cover the choice of cover, movement, rig checks and asset budgets. The example presets are optional.
- [Impact analysis](docs/IMPACT.md) and [review lists](docs/REVIEW.md) reuse previous successful checks and keep detailed output local.

## With and without ModKit

We checked GLB geometry, a ten-copy rendering budget, WAV duration, a missing package file and a truncated GLB. All 60 invocations matched the requested answers and exit codes.

| Five independent tasks | First use, visible tokens | Reuse, visible tokens |
| --- | ---: | ---: |
| Standalone Python | 712 | 135 |
| ModKit CLI | 552 | 552 |

The CLI saved 160 visible tokens (22.5%) when the comparison included writing each script. Saved scripts used fewer tokens and ran faster on every repeat. ModKit also reported broken references when a model was missing. These numbers cover commands, output and first-use script text. They do not measure total agent billing, development time or game FPS. [See the five tasks, timing samples and limitations](results/COMPARISON.md).

### What a check catches

In a temporary copy of the bundled mod, full validation passed. Truncating `mods/lab_unit/table.glb` to 64 bytes made `project validate --changed-only --brief` exit with code 1. It reported `glb.invalid`, identified the exact file and flagged the invalid header. Restoring the file made the same check pass. This tests one failure mode. Playtesting is still needed for animation, balance and behaviour in the game.

## Recommended development workflow

```mermaid
flowchart LR
    A[Define project rules] --> B[Inspect dependencies]
    B --> C[Edit a copy]
    C --> D[Run focused checks]
    D --> E[Verify in game]
    E --> F[Validate and build]
    D -->|Failure| C
```

Save the project rules and review list alongside the mod. Use brief output for routine checks and retrieve the detailed report when something fails. Run full validation for a release.

## More workflows

### Rendering tools

Check static prop budgets, generate distance tiers with Blender and compare ordinary instances with Godot MultiMesh batches under the same camera. A reusable static cell helper keeps level visibility independent.

- [Optimization workflow](docs/OPTIMIZE.md)
- [Full game and rendering trials](results/PERFORMANCE-0.7.md)

### Live development

Keep a private full-game session open for repeated model checks, captures, event counts and frame samples. A local fixture can run matched single-player benchmarks in separate game processes. The included sandbox fixture places 32 soldiers and eight vehicles. The comparison rejects differences in the recorded test conditions.

See [sessions and profiling](docs/LIVE.md) and [full game measurements](results/LIVE-0.6.md).

### API discovery

Build a private index of the installed SDK, loaded game scripts and selected native Godot classes. Query signatures, inspect related types and compare declarations across game builds. Check a mod's indexed GDScript references and identify files to review. After the first capture these queries work without launching Defilade.

```powershell
.\modkit.cmd engine snapshot --root $root --game $game --reuse
.\modkit.cmd engine related camera --root $root
.\modkit.cmd engine inspect sdk.get_camera sdk.get_vehicles sdk.register_hotkey --root $root
.\modkit.cmd engine events --root $root
.\modkit.cmd compatibility check --root $root --report
```

Set `$root` to a separate indexed workspace and `$game` to the full Windows game folder. See [API queries and compatibility](docs/ENGINE.md) and [measured lookups](results/ENGINE-0.5.md).

## In-game checks from 0.4

Check actual imports, skeletons, loop endpoints, attachment positions and motion in an isolated copy of the running game. Batch multiple models in one launch. Inspect the first four findings, open a detailed report or capture a PNG at a chosen animation phase. Explicit local adapters can test scripted movement.

Set `$game` to your own full Defilade folder with DefiladeSE installed. The first non-dry launch needs space for a private copy of the game pack. Keep the workspace outside the game.

```powershell
.\modkit.cmd godot doctor --game $game --root examples --dry-run
.\modkit.cmd godot batch godot-batch.json --game $game --root examples --report --task lab
.\modkit.cmd godot preview mods/lab_unit/table.glb --game $game --root examples --seconds 12
```

[Setup, runtime profiles and limitations](docs/GODOT.md) · [Measured game checks](results/GODOT-0.4.md)

## Blender automation from 0.3

Inspect Blender scenes, revise rigid components with JSON recipes, bake motion, export editable copies, compare rendered views and run a batch in one background process. Successful jobs on self-contained GLBs can be reused after verifying input and output hashes.

```powershell
.\modkit.cmd blender inspect static.glb --object Rotor --root examples
.\modkit.cmd blender apply static.glb --recipe studio.json --root examples --task lab
.\modkit.cmd blender batch studio-batch.json --root examples --report --task lab
.\modkit.cmd metrics --root examples --task lab
```

Local metrics are **on by default** for new workspaces. A measured command writes metadata under the selected root, including inspections. Set `--no-measure` for a single call or use `metrics disable` to persist an opt-out. Token counting is automatic when the optional offline tokenizer is available. See [measurements and privacy](docs/INTELLIGENCE.md).

[Blender guide](docs/BLENDER.md) · [Measured Blender workloads](results/BLENDER-0.3.md)

## Existing release analysis

Index an existing release from a separate workspace, request a single definition, trace dependencies and compare log runs. Group local measurements by task. The original 0.1 validation, animation, audio and build commands remain available.

```powershell
.\modkit.cmd index --root workspaces/lab --source "$PWD/examples" --validate-assets
.\modkit.cmd context table.glb --root workspaces/lab --measure
.\modkit.cmd metrics --root workspaces/lab
```

[Read-only workflow and CLI options](docs/INTELLIGENCE.md) · [Measured production results](results/PRODUCTION-0.2.md)

## Try it on Windows

From this checkout, use the included launcher with Python 3.10 or later. The source archive omits Python, the game and local tool installations.

```powershell
.\modkit.cmd doctor
.\modkit.cmd project inspect --root examples --json
.\modkit.cmd project validate --root examples --report
.\modkit.cmd project validate --root examples --changed-only
.\modkit.cmd animation validate contact.glb --root examples --profile rotor
.\modkit.cmd voice build voice.json --root examples
.\modkit.cmd build --root examples --dry-run
.\modkit.cmd build --root examples
.\modkit.cmd verify --root examples
```

The contact case intentionally exits 1 and identifies the collision at frame 15. The other example operations expect the dependencies described below. All examples use purpose-built geometry and synthetic tones. The example mod is a package-layout fixture. No in-game behavior is asserted.

## Installation

Use the checkout directly with `python -B -m modkit`, or install the package in an isolated environment.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\modkit.exe doctor --json
```

A source installation uses `python -m pip install .` and setuptools 77 or later. For an offline build with setuptools already installed use `python -m pip wheel --no-build-isolation --no-index --no-deps -w dist .`. From the checkout, `python -B -m modkit` works without installation. On Windows `modkit.cmd` honors `MODKIT_PYTHON`, then tries the adjacent local runtime and finally Python on PATH. Examples below use the shorter installed command `modkit`.

### Optional local tools

| Tool | Required for | Configuration |
|---|---|---|
| Full Windows Defilade and DefiladeSE | Optional in-game validation, scripted tests and preview | `--game` or `MODKIT_DEFILADE`. See [runtime setup](docs/GODOT.md). |
| Blender with its bundled glTF importer, exporter and NumPy | Evaluated mesh and animation checks, GLB preparation, fixture regeneration | Add Blender to PATH or set `MODKIT_BLENDER` to the executable. Tested with Blender 5.3.1. |
| FFmpeg with libvorbis | Preparing recordings and rendering banks | PATH or `MODKIT_FFMPEG`. WAV inventory works with Python alone. |
| Node.js and the Khronos gltf-validator package | Standards validation of GLB | PATH or `MODKIT_NODE`. Set `MODKIT_VALIDATOR_MODULE` to the absolute package directory. The CLI also looks under the Python environment's node_modules directory. |

Example for installing the optional validator on a connected build machine. The CLI never downloads packages itself.

```powershell
npm.cmd install --prefix .venv --ignore-scripts --no-audit --no-fund gltf-validator@2.0.0-dev.3.10
$env:MODKIT_VALIDATOR_MODULE = (Resolve-Path .venv\node_modules\gltf-validator).Path
.\.venv\Scripts\modkit.exe doctor
```

Use trusted executables and projects. The Blender worker disables automatic script execution. Native file parsers and external tools still run with local user permissions. Only run one writer per project at a time.

## Start a real project

Use a separate authoring or staging directory containing `mods/<id>/mod.json` and the files intended for distribution. Keep source scenes and takes outside that mod folder. Pass `--root` to select this directory consistently. A single absolute model path can also be inspected from a separate workspace.

```powershell
modkit project init --root work --mod mods/rover --dry-run
modkit project init --root work --mod mods/rover
modkit project inspect --root work --report
```

Review the generated file list, add profile expectations and declare dynamic references before building. Initialization writes `modkit.json` plus local metrics when enabled. All caches, counters, converted files and build artifacts go under `.modkit/`. A failed run can leave a previous successful release in place. Check the current exit status and checksum before using any artifact. The Godot commands and engine snapshot can launch a private game process. Release commands never install a mod.

## Guide

- [Agent playbook](AGENTS.md) covers handoff, diagnosis and production workflows.
- [CLI and JSON contract](docs/CLI.md) documents commands, output, cache rules and exits. [JSON Schema](docs/output.schema.json) describes default stdout. [Compact JSON](docs/brief.schema.json) applies to `--brief`.
- [DefiladeSE profile](docs/DEFILADE.md) documents configuration, dependencies and release boundaries.
- [Model and voice rules](docs/PIPELINES.md) specifies supported validation and conversion operations.
- [Dependencies and provenance](docs/PROVENANCE.md) maps local workflows to their implementations and limitations.
- [Evidence and timings](results/RESULTS.md) records execution on synthetic data and separate read-only compatibility checks.

## Reproduce the checks

The full local Windows run for 0.9.4 passed all 140 tests with the optional tools installed. The [CI workflow](https://github.com/veseliykit/Defilade-Agent-ModKit/actions/workflows/tests.yml) covers Python 3.10 and 3.12. Its integration coverage depends on the tools available on the runner.

From the checkout, configure tools as above and use the same Python environment for all calls. In the configured Windows checkout run `.\.runtime\Scripts\python.exe` in place of `python` and set `$env:MODKIT_BLENDER = Get-Content .runtime\blender.txt` for the worker tests.

```powershell
python -B -m unittest discover -s tests -v
python -B tests/benchmark.py
```

Tests use temporary copies of the examples. Unavailable Blender or FFmpeg integrations are explicitly skipped. The benchmark requires all three integrations and updates `results/measurements.json`. To regenerate the original fixtures in a disposable checkout, run `blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests/make_examples.py`. This replaces example inputs. Normal commands never regenerate fixtures.


## Local data and privacy

Project reports, caches and measurements live under `.modkit/` in the workspace. Local metrics are enabled by default. Pass `--no-measure` to skip recording a command or use `metrics disable` in the workspace. Keep private assets, game files and unsanitized logs out of public reports. See [project intelligence and privacy](docs/INTELLIGENCE.md).

## Development status

The project is under active development. Compatibility can change with Defilade and DefiladeSE updates. Future priorities include broader integration coverage, compatibility checks, profiling and onboarding. Please include a minimal reproducible example when suggesting a new workflow.

## Contributing

Bug reports, feature requests, reproducible test cases and contributions are welcome.

- [Report an issue](https://github.com/veseliykit/Defilade-Agent-ModKit/issues)
- [Contributing Guidelines](CONTRIBUTING.md)
- [Release History](CHANGELOG.md)

Please do not attach proprietary game files, credentials, private assets or unsanitized development logs to public issues.

## Author

Developed by [veseliykit](https://github.com/veseliykit).

## License and Attribution

Use, modification and redistribution are governed by the attribution and redistribution terms in [LICENSE](LICENSE).

Please credit the original author and include a link to this repository when required by those terms.

Third-party components and integrations remain subject to their respective licenses and distribution requirements.

See [Dependencies and Provenance](docs/PROVENANCE.md).

## Disclaimer

Defilade Agent ModKit is an unofficial, independently developed toolkit and is not affiliated with or endorsed by the developers of Defilade.

The toolkit is provided as is, without warranties. Always maintain backups of your projects before using automated development tools.

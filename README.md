# Defilade Agent ModKit

A local Python CLI for checking mod assets, motion, recording collections and release archives. A human author supplies the project contract. An agent can reuse it across sessions and query only the failures. Core checks run locally without a game install or an AI service. The optional Godot integration requires the full Windows game and DefiladeSE.

## Measured efficiency

A scripted, matched development trial reduced the visible task trace from 3,370 to 1,572 tokens (53.4%). Runtime was 55.44 s versus 56.24 s; no end-to-end speedup was demonstrated. These are not measurements of total model usage or billing. See [methodology](results/TASK-0.8.md).

## New in 0.8.0

Identify downstream scripts, units and factions before editing or after a change. Reuse successful GLB checks across invocations. Add `--brief` to minimize the visible response, and count a complete explicit task trace with `metrics transcript`.

```powershell
.\modkit.cmd project impact --root examples --file bake.json --brief
.\modkit.cmd review run impact-review.json --root examples --focus table.glb --brief
.\modkit.cmd review plan impact-review.json --root examples
```

[Commands and cache boundaries](docs/IMPACT.md) · [Measured development task](results/TASK-0.8.md)

## Review lists in 0.7.1

Run several checks with one CLI invocation. A short response identifies the checks needing attention. Full results stay in the local workspace. Retrieve any one result without rerunning its check. Use this for recurring authoring tasks and measure the wall time and response size against your existing workflow.

See [review commands](docs/REVIEW.md) and [measured overhead](results/REVIEW-0.7.1.md).

## Rendering tools in 0.7

Check static prop budgets, generate distance tiers with Blender and compare ordinary instances with Godot MultiMesh batches under the same camera. A reusable static cell helper keeps level visibility independent.

- [Optimization workflow](docs/OPTIMIZE.md)
- [Full game and rendering trials](results/PERFORMANCE-0.7.md)

## Live development in 0.6.0

Keep a private full-game session open for repeated model checks, captures, event counts and frame samples. A local fixture can run matched single-player benchmarks in separate game processes. The included sandbox fixture places 32 soldiers and eight vehicles. The comparison rejects differences in the recorded test conditions.

See [sessions and profiling](docs/LIVE.md) and [full game measurements](results/LIVE-0.6.md).

## API discovery in 0.5.0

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

From this checkout, use the included launcher with Python 3.10 or later. The repository does not include a configured local environment in `.runtime`. After extracting it on another machine, follow the installation steps below.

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

The CLI has no mandatory third-party Python packages. Create an isolated environment, install the package and call its entry point. The following commands install directly from the source checkout on Windows.

```powershell
py -3 -m venv .venv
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

From the checkout, configure tools as above and use the same Python environment for all calls. In the configured Windows checkout run `.\.runtime\Scripts\python.exe` in place of `python` and set `$env:MODKIT_BLENDER = Get-Content .runtime\blender.txt` for the worker tests.

```powershell
python -B -m unittest discover -s tests -v
python -B tests/benchmark.py
```

Tests use temporary copies of the examples. Unavailable Blender or FFmpeg integrations are explicitly skipped. The benchmark requires all three integrations and updates `results/measurements.json`. To regenerate the original fixtures in a disposable checkout, run `blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests/make_examples.py`. This replaces example inputs. Normal commands never regenerate fixtures.

## Permissions

See [LICENSE](LICENSE) for attribution and redistribution terms and [provenance](docs/PROVENANCE.md) for third-party boundaries. This is an unofficial toolkit.

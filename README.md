
# Defilade Agent ModKit

**Development. Automation. Runtime Intelligence. AI-Assisted Engineering.**

[![Version](https://img.shields.io/badge/version-0.8.0-blue)](CHANGELOG.md)
[![Python tests](https://github.com/veseliykit/Defilade-Agent-ModKit/actions/workflows/tests.yml/badge.svg)](https://github.com/veseliykit/Defilade-Agent-ModKit/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Architecture](https://img.shields.io/badge/architecture-local--first-olive)
![AI Integration](https://img.shields.io/badge/AI-integration-purple)
[![License](https://img.shields.io/badge/license-attribution-lightgrey)](LICENSE)

**Distribution:** [GitHub](https://github.com/veseliykit/Defilade-Agent-ModKit) | [Nexus Mods](https://www.nexusmods.com/defilade/mods/209) (currently unavailable)

## Overview

Defilade Agent ModKit is a comprehensive local development toolkit designed to simplify, automate and improve the development of mods for Defilade.

It combines asset validation, Blender automation, game engine intelligence, dependency analysis, live runtime testing, performance profiling and release management into a unified Python command-line interface.

ModKit is designed for both traditional developers and AI-assisted development workflows, including OpenAI Codex and Claude Code.

Instead of repeatedly inspecting entire projects, generating temporary scripts and manually validating assets, developers and AI agents can use structured, reusable and measurable workflows.

Core functionality runs locally without an AI subscription, API key or cloud service.

## Project at a Glance

| Metric | Result |
|---|---:|
| Current version | 0.8.0 |
| Reduction in measured task trace tokens | 53.4% |
| Automated test cases | 123 |
| Passed tests on Python 3.12 CI | 104 |
| Failed tests on Python 3.12 CI | 0 |
| Skipped integration tests | 19 |
| Successful CI configurations | Python 3.10 and 3.12 |

## Key Features

### Asset Validation and Diagnostics

- Inspect GLB models, animations and mod assets.
- Detect geometry, attachment and animation issues.
- Analyze model complexity and geometry budgets.
- Validate project structure and mod configuration.
- Generate structured diagnostic reports.
- Perform incremental validation.
- Cache successful asset validation results.

### Blender Automation

- Inspect scenes and individual model components.
- Modify rigid model components using reusable JSON recipes.
- Bake animations and mechanical motion.
- Export modified assets and editable source files.
- Generate distance-based geometry tiers.
- Compare rendered model previews.
- Execute multiple operations in a single background Blender session.

[Blender documentation](docs/BLENDER.md)

### Game Engine Intelligence

- Build a searchable local index of the installed game API.
- Discover classes, methods, signatures and events.
- Inspect SDK declarations and related types.
- Analyze GDScript references.
- Compare API declarations between game versions.
- Identify potential compatibility issues.
- Query existing indexes without repeatedly launching the game.

[Engine documentation](docs/ENGINE.md)

### Project Intelligence and Dependency Analysis

- Index existing mod projects and releases.
- Trace relationships between assets, scripts, units and factions.
- Identify downstream components affected by modifications.
- Analyze dependency impact before and after changes.
- Retrieve relevant definitions without scanning entire projects.
- Focus validation and review on affected components.

[Project intelligence](docs/INTELLIGENCE.md) |
[Impact analysis](docs/IMPACT.md)

### Live Runtime Testing

- Inspect actual game imports.
- Validate skeletons and attachment positions.
- Test animations and scripted movement.
- Capture in-game screenshots.
- Inspect runtime scene trees and properties.
- Maintain persistent private development sessions.
- Record runtime events and performance samples.
- Batch multiple checks into a single game session.

[Runtime integration](docs/GODOT.md) |
[Live sessions](docs/LIVE.md)

### Performance Profiling and Optimization

- Measure frame times and rendering performance.
- Analyze static geometry budgets.
- Compare controlled benchmark runs.
- Evaluate Godot MultiMesh batching.
- Generate distance-based geometry tiers.
- Compare vanilla and modded game performance under matched conditions.

[Optimization documentation](docs/OPTIMIZE.md)

### Audio and Voice Processing

- Inspect voice recording collections.
- Validate audio assets.
- Automate audio conversion.
- Build voice banks.
- Prepare recordings for distribution.

[Asset and audio pipelines](docs/PIPELINES.md)

### Release Management

- Validate release contents.
- Inspect mod packages.
- Detect missing dependencies.
- Build distribution archives.
- Verify generated packages and checksums.
- Establish reproducible release workflows.

## Designed for AI Coding Agents

AI-assisted mod development introduces a specific engineering problem: coding agents often spend substantial context and execution time repeatedly inspecting files, rediscovering APIs, validating assets and interpreting large diagnostic outputs.

ModKit addresses this problem by providing reusable local development infrastructure.

Its agent-oriented capabilities include:

- Compact machine-readable responses.
- Structured JSON output.
- Targeted source and API queries.
- Batch processing.
- Dependency-aware validation.
- Incremental project analysis.
- Persistent result caching.
- Focused review workflows.
- Persistent runtime sessions.
- Local task metrics.
- Explicit task transcript measurements.

A human developer defines the project contract. An AI agent can reuse that contract across sessions, retrieve relevant information and focus its attention on unresolved issues.

### Recommended Development Workflow

```mermaid
flowchart TD
    A[Human Developer] --> B[Project Contract]
    B --> C[AI Coding Agent]
    C --> D[Defilade Agent ModKit]
    D --> E[Asset and Project Analysis]
    D --> F[Blender Automation]
    D --> G[Game API Intelligence]
    D --> H[Runtime Validation]
    E --> I[Focused Diagnostic Results]
    F --> I
    G --> I
    H --> I
    I --> C
    C --> J[Validated Changes]
    J --> K[Release Package]
```

Read the [Agent Playbook](AGENTS.md) for detailed guidance on integrating ModKit into an AI-assisted development workflow.

## Measured Efficiency

ModKit includes reproducible measurements and benchmark reports rather than relying exclusively on theoretical performance claims.

### Matched Development Task

A scripted, matched development trial compared ModKit 0.7.1 and 0.8.0.

| Metric | v0.7.1 | v0.8.0 |
|---|---:|---:|
| Visible task trace tokens | 3,370 | 1,572 |
| Execution time | 55.44 s | 56.24 s |

**Measured reduction in visible task trace tokens: 53.4%.**

```text
v0.7.1  ████████████████████  3,370 tokens
v0.8.0  █████████             1,572 tokens
```

The measured workflow includes development operations, validation and release-related tasks.

No end-to-end execution speed improvement was demonstrated in this comparison.

These measurements describe explicit, visible task traces. They do not measure hidden model reasoning, total model token consumption, API billing or subscription usage.

[Full benchmark report and methodology](results/TASK-0.8.md)

### Additional Benchmark Reports

| Benchmark | Report |
|---|---|
| Focused review workflows | [Review 0.7.1](results/REVIEW-0.7.1.md) |
| Rendering and optimization | [Performance 0.7](results/PERFORMANCE-0.7.md) |
| Persistent runtime sessions | [Live 0.6](results/LIVE-0.6.md) |
| Game API discovery | [Engine 0.5](results/ENGINE-0.5.md) |
| In-game asset validation | [Godot 0.4](results/GODOT-0.4.md) |
| Blender automation | [Blender 0.3](results/BLENDER-0.3.md) |
| Production workflows | [Production 0.2](results/PRODUCTION-0.2.md) |

See the complete [Results Index](results/RESULTS.md).

## What's New in Version 0.8.0

- Dependency impact analysis before and after modifications.
- Identification of affected scripts, units and factions.
- Persistent caching of successful GLB validation results.
- Focused review workflows.
- Compact CLI responses through `--brief`.
- Explicit task transcript metrics.
- Improved context efficiency for AI-assisted development.

See the [Changelog](CHANGELOG.md) for previous releases.

## Requirements

### Core Requirements

- Python 3.10 or newer.
- Windows for the included launcher and full game integration.

The core CLI has no mandatory third-party Python packages.

### Optional Integrations

| Tool | Purpose |
|---|---|
| Defilade and DefiladeSE | In-game validation, runtime inspection and profiling |
| Blender | Model processing, evaluated geometry and animation checks |
| FFmpeg with libvorbis | Audio conversion and voice bank preparation |
| Node.js and Khronos glTF Validator | GLB standards validation |

Optional integrations are required only for their corresponding features.

## Installation

Download or clone this repository:

```powershell
git clone https://github.com/veseliykit/Defilade-Agent-ModKit.git
cd Defilade-Agent-ModKit
```

Create an isolated Python environment:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
```

Check your installation:

```powershell
.\.venv\Scripts\modkit.exe doctor --json
```

Alternatively, use the included Windows launcher:

```powershell
.\modkit.cmd doctor
```

The CLI can also be executed directly from the source checkout:

```powershell
python -B -m modkit
```

A source installation requires setuptools 77 or later.

### Offline Installation

With setuptools already installed:

```powershell
python -m pip wheel --no-build-isolation --no-index --no-deps -w dist .
```

ModKit does not automatically download optional dependencies.

### Optional Tool Configuration

| Environment variable | Purpose |
|---|---|
| `MODKIT_PYTHON` | Python executable |
| `MODKIT_BLENDER` | Blender executable |
| `MODKIT_FFMPEG` | FFmpeg executable |
| `MODKIT_NODE` | Node.js executable |
| `MODKIT_VALIDATOR_MODULE` | Khronos glTF Validator package directory |
| `MODKIT_DEFILADE` | Defilade installation directory |

Install the optional glTF validator on a connected build machine:

```powershell
npm.cmd install --prefix .venv --ignore-scripts --no-audit --no-fund gltf-validator@2.0.0-dev.3.10
$env:MODKIT_VALIDATOR_MODULE = (Resolve-Path .venv\node_modules\gltf-validator).Path
.\.venv\Scripts\modkit.exe doctor
```

## Quick Start

The repository includes purpose-built example assets and synthetic audio fixtures.

### Inspect a Project

```powershell
.\modkit.cmd project inspect --root examples --json
```

### Validate Assets

```powershell
.\modkit.cmd project validate --root examples --report
```

### Incremental Validation

```powershell
.\modkit.cmd project validate --root examples --changed-only
```

### Analyze Dependency Impact

```powershell
.\modkit.cmd project impact --root examples --file bake.json --brief
```

### Run a Focused Review

```powershell
.\modkit.cmd review run impact-review.json --root examples --focus table.glb --brief
```

### Inspect a Model with Blender

```powershell
.\modkit.cmd blender inspect static.glb --object Rotor --root examples
```

### Validate Animation

```powershell
.\modkit.cmd animation validate contact.glb --root examples --profile rotor
```

The contact example intentionally reports a collision at frame 15 and exits with status 1.

### Build a Voice Bank

```powershell
.\modkit.cmd voice build voice.json --root examples
```

### Build and Verify a Release

```powershell
.\modkit.cmd build --root examples --dry-run
.\modkit.cmd build --root examples
.\modkit.cmd verify --root examples
```

Some examples require the optional integrations described above.

The included example mod is a package-layout fixture. No in-game behavior is asserted.

## Start a Real Mod Project

Use a separate authoring or staging workspace containing the files intended for distribution.

```powershell
.\modkit.cmd project init --root work --mod mods/rover --dry-run
.\modkit.cmd project init --root work --mod mods/rover
.\modkit.cmd project inspect --root work --report
```

Review the generated file list, define profile expectations and declare dynamic references before building.

Keep source scenes and recordings outside the distributable mod folder.

Caches, counters, converted files and build artifacts are stored under `.modkit/`.

A failed build can leave an earlier successful release in place. Always verify the current exit status and checksum before distributing an artifact.

## Advanced Workflows

### Game API Discovery

Set `$root` to a separate indexed workspace and `$game` to your full Windows Defilade installation.

```powershell
.\modkit.cmd engine snapshot --root $root --game $game --reuse
.\modkit.cmd engine related camera --root $root
.\modkit.cmd engine inspect sdk.get_camera sdk.get_vehicles sdk.register_hotkey --root $root
.\modkit.cmd engine events --root $root
.\modkit.cmd compatibility check --root $root --report
```

The local API index can be queried without repeatedly launching the game.

[Engine documentation](docs/ENGINE.md)

### In-Game Validation

```powershell
.\modkit.cmd godot doctor --game $game --root examples --dry-run
.\modkit.cmd godot batch godot-batch.json --game $game --root examples --report --task lab
.\modkit.cmd godot preview mods/lab_unit/table.glb --game $game --root examples --seconds 12
```

Full runtime integration requires DefiladeSE. The first non-dry launch requires sufficient storage for a private copy of the game pack.

Keep the development workspace outside the original game installation.

[Runtime documentation](docs/GODOT.md)

### Blender Batch Processing

```powershell
.\modkit.cmd blender apply static.glb --recipe studio.json --root examples --task lab
.\modkit.cmd blender batch studio-batch.json --root examples --report --task lab
.\modkit.cmd metrics --root examples --task lab
```

[Blender documentation](docs/BLENDER.md)

### Existing Release Analysis

```powershell
.\modkit.cmd index --root workspaces/lab --source "$PWD/examples" --validate-assets
.\modkit.cmd context table.glb --root workspaces/lab --measure
.\modkit.cmd metrics --root workspaces/lab
```

[Project intelligence documentation](docs/INTELLIGENCE.md)

## Documentation

| Document | Description |
|---|---|
| [Agent Playbook](AGENTS.md) | AI-assisted development workflows |
| [CLI Reference](docs/CLI.md) | Commands, arguments and output contracts |
| [Defilade Integration](docs/DEFILADE.md) | Game-specific configuration |
| [Blender](docs/BLENDER.md) | Model automation |
| [Engine Intelligence](docs/ENGINE.md) | API discovery and compatibility |
| [Godot Runtime](docs/GODOT.md) | In-game testing |
| [Live Sessions](docs/LIVE.md) | Persistent runtime workflows |
| [Project Intelligence](docs/INTELLIGENCE.md) | Indexing, context and metrics |
| [Impact Analysis](docs/IMPACT.md) | Dependency-aware validation |
| [Review Workflows](docs/REVIEW.md) | Focused checks |
| [Optimization](docs/OPTIMIZE.md) | Rendering and geometry optimization |
| [Asset Pipelines](docs/PIPELINES.md) | Model and audio processing |
| [Output Schema](docs/output.schema.json) | Machine-readable output |
| [Brief Schema](docs/brief.schema.json) | Compact machine-readable output |
| [Provenance](docs/PROVENANCE.md) | Dependencies and third-party boundaries |
| [Benchmark Results](results/RESULTS.md) | Measurements and evidence |

## Automated Testing

ModKit includes automated tests and GitHub Actions continuous integration.

The initial v0.8.0 GitHub Actions workflow completed successfully on Python 3.10 and Python 3.12.

### Confirmed Python 3.12 Results

| Result | Count |
|---|---:|
| Total test cases | 123 |
| Passed | 104 |
| Failed | 0 |
| Skipped | 19 |
| Test execution time | 42.961 seconds |

The skipped tests include integrations requiring optional external tools such as Blender and FFmpeg.

These results do not establish full in-game compatibility or complete integration coverage.

### Run Tests Locally

```powershell
python -B -m unittest discover -s tests -v
```

### Reproduce Benchmarks

```powershell
python -B tests/benchmark.py
```

The benchmark requires the configured external integrations and updates `results/measurements.json`.

Tests use temporary copies of the example assets.

To regenerate fixtures in a disposable checkout:

```powershell
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests/make_examples.py
```

This replaces example inputs. Normal development commands do not regenerate fixtures.

[GitHub Actions](https://github.com/veseliykit/Defilade-Agent-ModKit/actions)

## Local-First Architecture and Privacy

ModKit runs locally on your computer.

- No mandatory cloud services.
- No mandatory AI subscription.
- No mandatory API keys.
- Local project indexes and validation caches.
- Local diagnostic reports and task metrics.
- Separate development workspaces.
- Isolated game runtime environments.

Local metrics are enabled by default for new workspaces. Measured commands write metadata under the selected workspace.

Use `--no-measure` to disable measurement for an individual command or `metrics disable` to persist an opt-out.

Use trusted executables and projects. The Blender worker disables automatic script execution, but native file parsers and external tools still operate with local user permissions.

Only run one writer per project at a time.

See [Project Intelligence and Privacy](docs/INTELLIGENCE.md).

## Development Status

Defilade Agent ModKit is in active development.

Version 0.8.0 includes experimental and evolving functionality. Compatibility may change as Defilade, DefiladeSE and the toolkit itself receive updates.

The project has received initial positive feedback from members of the Defilade modding community. This feedback is qualitative and does not constitute an independent performance benchmark.

## Proposed Roadmap

Potential future development areas include:

- Expanded integration test coverage.
- Improved automated compatibility checks.
- Additional reusable development workflows.
- More comprehensive performance profiling.
- Further reductions in AI context overhead.
- Improved documentation and onboarding.
- Additional community-driven features.

These are proposed development directions, not guaranteed release commitments.

## Contributing

Bug reports, feature requests, reproducible test cases and contributions are welcome.

- [Report an issue](https://github.com/veseliykit/Defilade-Agent-ModKit/issues)
- [Contributing Guidelines](CONTRIBUTING.md)
- [Release History](CHANGELOG.md)

Please do not attach proprietary game files, credentials, private assets or unsanitized development logs to public issues.

If ModKit helps your development workflow, consider sharing your experience or starring the repository.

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

---

**Build better mods. Reduce redundant work. Make development measurable.**

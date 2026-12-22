# Dependencies, provenance and boundaries

This is a local engineering build. The implementation uses project-local workflows identified by the private toolkit audit. That audit remains outside the distribution. No general permission to release this code or its inputs has been established by the audit. Review authorship, source rights and applicable dependency terms before public distribution.

## Implementation lineage

| Local evidence | Reused behavior and adaptation |
|---|---|
| T01 · release archive writer | Sorted file packaging, sidecar rejection, read-back and SHA-256 form the basis of project.py. The new adapter adds explicit inputs, normalized metadata, checksums and manifest checks. |
| T02–04 · model and kit validators | asset.py preserves GLB header and embedded-image checks, mesh and triangle totals, role-specific channels and material requirements. worker.py generalizes finite vertex, UV and area checks. |
| T03, T05–06 · movement, fit and surface tests | Evaluated coordinates, static drift, endpoint comparisons and Blender BVH checks use object pairs in a shared frame. Generic vertex-to-surface sampling replaces model-specific ring and ray-grid assumptions. |
| T07–08 · articulated and distance workflows | Blender local rotations support wheel turns and sinusoidal articulation. Travel sampling applies the signed-distance phase rule. Model-specific track layouts and game-owned runtime scripts are excluded. |
| T62–69 · recording and coverage workflows | voice.py uses the shortest assigned recording window, PCM length checks, FFmpeg resampling, bounded tempo, gap insertion, timed bank assembly and coverage. Input is a new neutral slot manifest. The earlier browser catalogue, real dialogue, game-specific mappings, runtime meter and extracted references are excluded. |
| Community DefiladeSE documentation | The manifest adapter follows the installed SDK guide's manifest section. No loader, game source, third-party SDK payload, PCK contents or extracted data is shipped. |

The examples are synthetic cubes, generated material colors and sine waves from [make_examples.py](../tests/make_examples.py). The GDScript fixture declares a simple file reference. It contains no host implementation. The model tests and benchmark use temporary copies. Production compatibility measurements record counts and findings only.

## External components

| Component | Role and packaging |
|---|---|
| Python 3.10+ and standard library | Core, CLI and tests. The build backend uses setuptools 77+. The wheel has no mandatory third-party Python dependencies. |
| [Blender](https://github.com/blender/blender) and [glTF-Blender-IO](https://github.com/KhronosGroup/glTF-Blender-IO) | External process with bpy, mathutils and NumPy supplied by Blender. Blender identifies the GNU GPL in COPYING. The glTF add-on repository identifies Apache-2.0. Review worker distribution terms independently. |
| [Khronos glTF Validator](https://github.com/KhronosGroup/glTF-Validator) and Node.js | Optional Apache-2.0 validator via Node's gltf-validator package. No bundled implementation. Installation is separate. |
| [FFmpeg](https://ffmpeg.org/legal.html) | Optional external executable for audio production. License terms depend on its build options and linked components. No codecs or binaries are included. |
| [DefiladeSE](https://www.nexusmods.com/defilade/mods/3) | External compatibility target and optional local runtime dependency. The referenced SDK's own MIT notice does not grant rights to the game or other mods. |

The private local runtime may contain installed dependencies and machine-specific settings. Exclude .runtime, virtual environments, caches, intermediate output, staging projects and logs from distribution. The wheel contains the modkit package and its metadata. The separate source bundle includes project files, original fixtures, tests, documentation, sanitized results and the wheel. No external publication took place.

## 0.2 additions

The index, graph, history, diagnostics and counters use the Python standard library. The index reads source text as data. It never imports indexed modules. Only explicit symbol requests return indexed source text. The development benchmark runs a trusted previous wheel and a local Node tokenizer. These components and the private workspace stay outside the portable bundle.

Optional offline token counts use [js-tiktoken](https://www.npmjs.com/package/js-tiktoken), tested with 1.0.21, distributed under MIT according to the installed package metadata. Counts describe a selected encoding of CLI output. They cannot establish account usage or billing. The benchmark stores only aggregate measurements. Treat reports, local notes, caches and logs as private working data.

## 0.3 additions

The Blender queue, edit schema, cache receipts, framing and visual comparison are implemented in [blender.py](../modkit/blender.py) and [scene_ops.py](../modkit/scene_ops.py). They invoke a separately installed Blender and use its Python API, bundled NumPy, Cycles renderer, mesh modifiers and glTF importer/exporter. The existing worker supplies rigid loop baking. The distribution includes no Blender executable, game model, private job, rendered game image or telemetry record. Review Blender Python integration licensing before any public release. The token counter remains an optional external dependency and now activates automatically when installed.

## 0.4 additions

[godot.py](../modkit/godot.py) and [runtime.gd](../modkit/runtime.gd) implement the host launcher and an original review mod in GDScript. They call the user's installed DefiladeSE API and the game's existing Godot runtime. The Windows host, pack, SDK files, library binaries, private adapters and game models are outside the distribution. A locally created pack copy is private installation data. Never include it in a public release. The portable examples use the synthetic models above. The benchmark summary contains aggregate measurements only. No public release is authorized by these tests.

## 0.5 additions

[engine.py](../modkit/engine.py) and the extra inventory step in [runtime.gd](../modkit/runtime.gd) use runtime reflection and the built-in event catalogue from the user's installed SDK. The bridge collects declarations without property samples. Snapshot files, SDK sources and private game API inventories are excluded from the wheel and source archive. Unit tests use synthetic declarations. Timing records include aggregate results.

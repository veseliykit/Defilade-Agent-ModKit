# Verification record · ModKit 0.1.0

## Environment and acceptance

Local Windows run with Python 3.13.13, Blender 5.3.1, Node.js 26.13, Khronos gltf-validator 2.0.0-dev.3.10 and FFmpeg 9.1 with libvorbis. No game process, network service or AI API was needed for these checks.

**34 tests passed in 15.162 seconds, zero skipped.** See [unittest output](unittest.txt) and [test source](../tests/test_modkit.py). The suite uses disposable copies and subprocess calls to the CLI. It includes valid inputs, deliberate errors, rigid motion export, direct .blend export, repeated builds, cache invalidation, CLI status codes and source preservation.

The wheel was installed offline into an isolated local environment. Its installed entry point ran doctor, animation validation, voice preflight, build and verify from the example workspace. The installed build verified all three archive entries and produced the same ZIP hash as the source run.

## Repeated tasks

[Machine-readable measurements](measurements.json) come from [benchmark.py](../tests/benchmark.py). Each row is one top-level CLI invocation, executed twice. Timings are wall-clock milliseconds including Python startup and child processes. Bytes count the complete standard output stream including its newline. The harness independently decodes the rendered bank outside the timed interval. Both trials use the same temporary workspace. Each full build revalidates the payload before the warm incremental check.

| Task | Calls per trial | Trial 1 ms | Trial 2 ms | Output bytes 1 / 2 | Repeated observation |
|---|---:|---:|---:|---:|---|
| `asset prepare static.glb --profile bake.json` | 1 | 1306.12 | 1266.72 | 623 / 623 | 36 triangles, one moving part, zero endpoint gap |
| `animation validate contact.glb --profile rotor` | 1 | 679.67 | 700.44 | 975 / 975 | Expected failure at frame 15, exit 1 |
| `voice build voice.json` | 1 | 227.84 | 230.51 | 350 / 350 | Two takes, one decoded bank |
| `build` | 1 | 731.51 | 807.67 | 445 / 445 | Three members verified |
| `project validate --changed-only` | 1 | 129.44 | 153.91 | 241 / 241 | One model reused, zero models processed |

The contact pose is independently asserted in test_known_collision. The deliberately displaced fixture also triggers animation.drift and animation.loop. With an explicit contact exception, the pair passes. Altering the validation profile forces reprocessing, and an invalid GLB blocks archive creation. Truncated or duplicate audio, missing recordings, undeclared output files, invalid IDs, dependency cycles and corrupted ZIPs fail their respective checks.

| Artifact compared across both trials | Matching SHA-256 |
|---|---|
| Prepared synthetic GLB | `ce2ff6c6f59719e7c45c78ee967978fc8e2d67a223711db596a701ca6c8cec39` |
| Decoded mono PCM from Ogg Vorbis | `d7af934752cf0aa4224bc21a8a9ded12830446238523507d4ba39d96fb760cec` |
| Distribution ZIP for the synthetic mod | `911e412be153696d74b5cbfb958789d4c37f7efcc71d9cd26ceb8b75c5228eed` |

The PCM measurement avoids relying on container-specific stream identifiers. The synthetic packaging fixture uses the checked-in table.glb. Preparation and voice assembly create separate outputs. No output is implicitly copied into the package.

## Repetitive work and baseline

The prior project audit documented operations and scripts. It did not retain comparable elapsed times, token counts, diagnostic byte totals or exact command histories for these fixtures. No historical savings ratio can be established. The following counts distinguish tasks consolidated into one call from actual processing avoided.

| Evidence | Prior workflow and current comparison |
|---|---|
| T02–07 | Separate model-specific scripts covered motion authoring, export, geometry checks, pose checks and clearance. The preparation command executes these five stages under a reusable profile. Neither timed call needed a temporary script. The stages still run internally. |
| T63 | The prior builder already automated timed assembly. The new invocation renders two takes and one bank without editing fixed project paths or counts. No reduction in historical command count is claimed. |
| T01 | The former archive writer already verified the ZIP. A single build now also checks the SDK manifest, dependency graph and model contract. There is no measured historical command baseline for the combined task. |
| Direct incremental comparison | Each full build processed one GLB. Each immediately following incremental validation reused it. Across the two warm checks this eliminated **two repeated GLB validation jobs**, including two Blender evaluation launches and two Khronos file-validation calls. Version probes and source hashing still occurred. The separate trust-stat test reused three payload hashes. |

Ten measured task invocations required zero generated diagnostic scripts and zero edits to validation logic. These are small fixture results for this workstation. They cannot establish production-wide performance or AI cost savings.

## Read-only compatibility checks

- The retail-facing version 0.20.1 manifest passed the adapter's manifest checks. The archive comparison helper confirmed 70 expected member paths and matching SHA-256 values against the unpacked release. This used the existing release directly. No project configuration was written into it.
- An existing animated vehicle GLB yielded 64,752 triangles and 202 direct targets. Nine sampled frames covered the 0–180 interval. The sampled endpoint displacement was zero. Khronos reported two NODE_SKINNED_MESH_NON_ROOT warnings and zero errors. Review the parent transforms on the skinned mesh nodes in the intended runtime.
- No live deployment, SDK load, multiplayer behavior, in-game audio playback or visual sign-off was tested. The sample case exercises a neutral model and cannot establish compatibility for every production rig.

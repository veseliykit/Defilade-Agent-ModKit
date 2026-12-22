# Model and animation checks in Defilade

ModKit 0.4 runs the user's full Windows build of Defilade and loads the user's DefiladeSE SDK. Its temporary review mod calls the SDK's glTF loader, adds each model to a separate Godot world in the running game and inspects actual nodes and animation playback. The window stays minimized during automated checks. A preview uses a dedicated camera and lights. A match, terrain, faction spawning, combat effects and the multiplayer simulation are outside these tests.

## Start with the supplied fixture

Set `$game` to an absolute, trusted installation directory containing the full game, its matching DLLs and an installed DefiladeSE. Set `$root` to a separate workspace with enough disk space for a private copy of the pack. In this example that workspace is the supplied examples folder. Use a single writer per workspace.

```powershell
$root = (Resolve-Path examples).Path
$env:MODKIT_DEFILADE = $game
modkit godot doctor --root $root --dry-run
modkit godot doctor --root $root --report
modkit godot validate mods/lab_unit/table.glb --profile godot-rotor.json --root $root --report
modkit godot batch godot-batch.json --root $root --report --task rotation
modkit godot preview mods/lab_unit/table.glb --view hero --phase 0.25 --seconds 12 --root $root
modkit metrics --task rotation --root $root
```

Use [the motion profile](../examples/godot-rotor.json) and [the two-job manifest](../examples/godot-batch.json) as starting points. The game location can also be supplied as `--game` or the `game` property of a private `modkit.godot.json` in the workspace. Resolution order is CLI, environment, then workspace config. Keep that file out of release archives. A standalone Godot editor cannot provide the game scene and SDK APIs.

| Command | What it establishes |
|---|---|
| `godot doctor` | Validates installation files, then checks the game version, engine, display, private user directory, game scene and offline multiplayer state without loading a test asset. |
| `godot inspect MODEL` | Runs default runtime checks and reports actual triangle, mesh, bone and motion counts. Add `--report` for the node tree, material names and clip traces. |
| `godot validate MODEL --profile FILE` | Uses the same engine path and adds explicit author expectations. A profile is optional for single jobs, including inspect and preview. |
| `godot batch FILE` | Runs 1–64 jobs in order in one game process. Each job requires a GLB `source` and accepts a `profile` object or workspace-relative JSON path. Repeated models are allowed. Each job gets a new scene instance. The loaded mod and host are shared. |
| `godot preview MODEL` | Captures one 768 × 768 PNG at a normalized phase of the first matching animation, or the static pose. Camera views are `hero`, `front`, `back`, `side` and `top`. Use `--phase` from 0 to 1. `--seconds 1` through `120` shows playback after capture. Hold A or D to orbit, tap Space to pause or resume, hold the arrow keys left or right to scrub, and press Escape to finish. Playback repeats in the review window without rewriting the asset. The default 0 keeps the window hidden. |

A dry run checks inputs and the local installation without starting the game or writing files. Set `--timeout` from 15 to 600 seconds for process time, including playback. File staging is separate. The default checks and all previews use the real renderer and require a working Windows graphics session. Reserve `--headless` for explicitly requested mod self-tests that only run with a dummy renderer. An early single-asset experiment with that backend failed during engine shutdown.

### Workspace and security

- Use local GLBs, absolute paths or `@/path/to/file.glb` in an [indexed external release](INTELLIGENCE.md). Inputs must be self-contained. The game receives private copies. The CLI checks source digests again after playback.
- The first launch caches a private `Defilade.pck` under `.modkit/godot/pack/`. The tested pack takes about 6.38 GB. Size and modification time identify changes. Use `--refresh-pack` after replacing the game if in doubt. Only the private copy is hard-linked to the temporary session when possible. A fallback copy takes additional space. Reuse never skips a requested game check.
- Each launch stages a disposable executable, matching libraries, three SDK scripts, the review mod and selected inputs under `.modkit/godot/`. It redirects Windows user-data environment variables, uses dummy audio and verifies the user-data path in Godot. It avoids starting or joining a match. This isolation concerns files and the loaded mods. It provides no security boundary or network firewall. Only use trusted binaries, files and scripts.
- The tool does not install a mod, patch a game file or deploy to a running session. Neither the game nor the SDK is included. Respect the terms of your installation. Keep the pack, mod, logs, receipts, screenshots and private adapters local. After all processes exit the private cache may be removed to reclaim disk space.

## Runtime profiles

A runtime profile is separate from the Blender profile. Use Godot coordinates (Y up) and imported node names. Named node checks require an unambiguous exact name. Pose checks also accept exact model-relative paths from a report, including `SkeletonPath:BoneName` and `MeshPath#0` for the first blend shape.

| Fields | Interpretation |
|---|---|
| `required`, `parents` | List of node names, and a dictionary of child to direct parent. |
| `materials` | Require an active material on every surface. The default is false. |
| `mounts` | Array of objects with `object`, `base`, `offset` and `tolerance`. Compare the child origin in the base's local space at import and at each sampled phase. |
| `clip_count`, `clip` | Count all imported animations except RESET. Optionally select a clip by name for sampling. |
| `targets`, `fixed`, `moving` | Expect direct animation targets, stable poses or detectable motion for each sampled clip. |
| `samples`, `tolerance`, `min_motion` | 2–121 equally spaced samples including endpoints, default 9. Default tolerance is 0.0001. Motion threshold defaults to tolerance. |
| `loop`, `require_motion` | Optionally compare endpoints. Existing clips must show movement by default. Explicit true also requires a clip. Set false for deliberately stationary clips. |
| `driver`, `probe` | Explicit opt-ins to trusted scripts as described below. |

For consistent comparisons the runtime uses the sibling index for anonymous physical bone simulator nodes in place of Godot's process-wide counter. The probe compares Godot's imported triangle count with the GLB reader, checks nonempty geometry, finite transforms, skinned mesh skeletons and bind presence. It checks track node paths and transform-track bones. It measures the largest change from the starting pose across global origin, basis vectors and blend weights. These are different units. Review the trace and set thresholds for the asset. A closed endpoint alone does not establish a smooth loop. Loop wrapping, repeated phases, multiple animation players, unobserved between-sample motion, visual clipping and material appearance require further review. A preview uses the first matching clip. Script-only assets require an explicit behavioral test. Their preview shows the pose left by the test.

## Trusted mod behavior

Pass `--mod PATH` to stage one independent mod with no manifest dependencies. Its entry point executes with local user permissions. `--self-test` also passes the mod-specific `--ID-check` argument. Supply one or more `--expect "exact message"` arguments to check literal messages attributed to that mod ID. For a mod gated on the headless display backend, combine `--self-test` with `--headless` in inspect, validate or batch. The CLI checks that the actual display backend matches the requested mode. This is a convention for cooperating mods. The general CLI does not infer a test interface from arbitrary mod code.

The optional `driver` object contains a mod-relative `script` path to a GDScript class, a `label` and a `pivot` node name. The driver must support `bind(model, label, {})`, one AnimationPlayer with an assigned animation, a positive `period` and `sample(distance, yaw)`. The review compares animation position at four signed or wrapped distances and checks independent pivot yaw. Select either a driver or a named clip.

For other conventions, use `--adapter PATH.gd` with a per-job `probe` string. The adapter runs an `evaluate(model, api, kind)` method synchronously. Return a JSON-compatible dictionary with a nonempty `checks` dictionary of booleans. Every value must be true. Additional result fields are private report details. A batch manifest alone cannot opt into running additional code.

## Evidence and errors

Read the compact result first. `--report` stores the complete receipt under `.modkit/reports/godot-MODE.json`, replacing the previous report for that mode. PNG output is identified by `metrics.preview`. Request identity, a private user directory, an offline game scene, version, job order, clips and pose traces are checked before accepting evidence. Missing evidence is inconclusive. Failed expectations or runtime errors fail the check. A generic Godot resource census at shutdown is reported separately as `godot.shutdown`. Compare the message with an empty `godot doctor` run. Other engine errors remain failures. Use the exit code and status together.

The default [local metrics](INTELLIGENCE.md) include game process count, game time and samples. [Production results](../results/GODOT-0.4.md) describe paired time and output measurements and the limits of these checks.

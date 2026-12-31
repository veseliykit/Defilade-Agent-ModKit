# Background Blender automation

The CLI runs a finite queue in a separate Blender process with factory settings and script auto-execution disabled. The interactive desktop scene is left alone. Use trusted inputs. These controls do not isolate an untrusted file from the operating system. The implementation was exercised on Windows with Blender 5.3.1 and Python 3.13.13.

## First review

Run the following inside the checkout after configuring Blender as described in the [installation guide](../README.md).

```powershell
$root = "$PWD/examples"
$env:MODKIT_TASK = "lab-review"
modkit blender inspect static.glb --object Rotor --root $root
modkit blender apply static.glb --recipe studio.json --dry-run --root $root
$job = modkit blender apply static.glb --recipe studio.json --root $root --report | ConvertFrom-Json
if ($job.exit -ne 0) { throw $job.code }
$folder = $job.metrics.output
modkit blender compare static.glb "$folder/model.glb" --frames 0,8 --views hero,right --root $root
modkit metrics --root $root
```

Open sheet.png in the returned folder. The sample exports model.glb and model.blend, preserves the input, animates a rotor with a child indicator and checks the exported relative offset across five samples. The generated blend contains the editable model before studio lighting and review cameras are added.

When inspecting an existing release, use an external workspace and `index --source` as described in [source context](INTELLIGENCE.md). The path syntax `@/mods/lab_unit/table.glb` retrieves an exact indexed file and verifies its hash. Plain relative paths, including profile and attachment paths inside recipes, resolve against the workspace root. Absolute paths are allowed for trusted inputs. The editor never writes into an external source. Use a workspace outside the mod.

## Command reference

| Command | Purpose |
|---|---|
| `blender inspect FILE [--object NAME]` | Return evaluated mesh counts, world dimensions, active interval and up to eight mesh names. Select one object to query local coordinates, parent, scale and origin. A mesh focus narrows geometry totals. An empty or armature focus retains the scene totals. Full object, UV, bone and material lists are in the report. |
| `blender preview FILE` | Render one or more views of a GLB or blend file with consistent framing and lights. |
| `blender compare BEFORE AFTER` | Render paired views from identical poses of the camera using the union of both bounds. The sheet shows original, candidate and absolute difference from left to right. |
| `blender apply FILE --recipe edits.json` | Apply an ordered list of operations, optionally bake animation from a profile, validate a GLB export and render previews. Default export is GLB. |
| `blender batch jobs.json` | Process one to 64 distinct jobs in a shared worker. The manifest contains a jobs array. Each entry supplies source and optional recipe fields. A job with only source performs inspection. A second path in other requests comparison. |
| `--fresh` | Force scene work even if a reusable result exists. |
| `--dry-run` | Check files, schema, numeric bounds and GLB container inputs without launching Blender or persisting results. Object names and evaluated results require execution. |
| `--report` | Store full details, per-job status evidence, artifact hashes and available diagnostic details under .modkit/reports. |

Use [the example recipe](../examples/studio.json) or [the mixed batch](../examples/studio-batch.json) as a starting point. Each batch job resets Blender before loading. A malformed manifest stops preflight. A scene error is isolated to its job where possible. The overall response reports failure if any job fails. Inspect the report for the full list and check the exit code before using results. A single-job batch uses the single-job response format.

## Rendering

Preview and compare accept the following switches. JSON recipes use the corresponding underscored keys with arrays for views and frames.

| Switch | Behavior |
|---|---|
| `--views hero,front,right,top` | Default view order. Additional choices are rear, left and back. Front looks from negative Y, right from positive X and top from positive Z. Model conventions may differ. |
| `--frames 0,8,15` | Integer frames. The default is the source scene start. Imported GLBs use 30 fps unless the job profile sets fps. Multi-frame sheets retain common framing. |
| `--object NAME` | Isolate one named mesh in the image. Comparison requires that name on both sides. |
| `--size 512 --samples 6` | Square view size in pixels, allowed range 96–2,048. Cycles samples range from 1 to 64. Each job is limited to 48 rendered views and 24 million rendered pixels. |
| `--style material` | Render imported materials. Choose clay for a uniform geometry view. |
| `--max-change 0.02` | Comparison only. Fail if more than 2% of pixels in any view change beyond the channel threshold. A failed comparison keeps its evidence sheet. |

The CPU renderer uses orthographic cameras, a fixed seed, AgX, soft area lights and a neutral background. PNGs are kept individually and assembled into a sheet. The comparison reads Blender's decoded RGB pixel values. A pixel counts when any absolute channel difference exceeds 0.035. The compact fraction is the maximum across the selected views. Individual fractions follow the frame-major view order in the report. Small differences may be sampling, color, shadow or denoising changes. Choose representative views and review the sheet. No automatic judgment of visual quality is made. These renders do not simulate game shaders, seasonal effects or scene attachments supplied by runtime scripts.

## Recipe fields and operations

A recipe can contain steps, exports, profile, views, frames, size, samples, style and object. An export list can contain glb, blend or both. An empty export list permits preview-only edits. A profile is a [validation and bake profile](PIPELINES.md) or a path to its JSON file. It requires a GLB export. Batches add source and optionally other and max_change. Comparison jobs cannot modify their inputs.

Every operation uses op and object. Edits are applied in order. Use the resulting name for later steps. User-supplied scripts, expressions and arbitrary operator names are not accepted. Vectors use Blender space. Distances are Blender units, rotation uses XYZ Euler degrees and scale is positive. Parenting uses explicit base-local offsets.

| op | Additional fields | Effect |
|---|---|---|
| rename | name | Assign a unique object name. |
| duplicate | name | Copy one object and its mesh data. Children are excluded. |
| append | file, name | Bring a named rigid mesh from another local static GLB into the scene under a new name. Use attach to place it. |
| transform | location, rotation_deg, scale | Set supplied local transform channels. At least one is required. |
| attach | base, offset, optional rotation_deg | Set direct parent, clear the parent inverse and place the child relative to the base. Cycles fail. |
| socket | name, offset, optional rotation_deg | Add an empty under the named object as a locator. |
| pivot | offset | Move a mesh origin by a local vector, compensating vertices and child parent-inverse transforms. |
| material | optional slot, color, roughness, metallic | Copy the material locally and change selected constant Principled inputs. Use zero-based slot and linear RGB values in [0,1]. Linked inputs are refused to preserve textures. |
| decimate | ratio | Apply Blender's collapse modifier with a target fraction strictly between zero and one. The final triangle count must decrease and remain positive. |

Rigid edits exclude constrained objects, existing object animation, non-object parenting, vertex groups, shape keys and modifiers. Inspection and rendering support animated and skinned inputs. Use a static input for new rigid baking. Exports of multi-clip GLBs are refused. The blend exporter rejects external libraries and tries to pack file textures. Keep original scenes for complex rigs, linked resources and advanced shader work. GLB checks cover triangle count, mesh names, prior targets and skin counts where available, and configured profile checks. Blender import/export can still change custom data or materials.

## Storage and measurement

Each job uses a private .modkit/blender directory keyed by input paths, content hashes, effective settings, tool metadata and relevant implementation versions. Each successful job has receipt.json and its generated files. The cache rechecks output hashes and reruns damaged jobs. Blend inputs always run because external dependencies can change. Failed jobs and GLB checks with an unavailable validator do not qualify for reuse. After upgrading add-ons or changing render drivers, use --fresh. Avoid concurrent writers in one workspace.

A batch normally uses one Blender process. Motion, mount or geometry validation of an exported GLB can launch an additional worker to evaluate the exported asset independently. The launch count includes those processes. The standard counters include time, cache reuse, stdout size and local token counts when available. Worker time on a prior successful scene is reported separately for cache hits. See [production measurements](../results/BLENDER-0.3.md).

## Optional Codex skill

Run `python -m modkit.install_blender_skill` from the package environment or checkout. This copies [Blender game art](../modkit/skills/blender-game-art/SKILL.md) into the current Codex skills directory. It preserves any differing local copy. Invoke `$blender-game-art` for authored modeling, retopology, materials, rigging and GLB checks. The bundled Blender script reports evaluated topology and source weights. The standard CLI remains independent of Codex.

## Skinned infantry

See [infantry proportions, budgets and one-pass variant export](INFANTRY.md).

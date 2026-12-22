# Model and voice rules

## GLB inspection and validation

The common reader targets self-contained GLB 2.0 files with an active scene, one BIN buffer, triangle lists and standard image references. It reads JSON metadata up to 64 MiB, checks lengths, accessors used by the profile and relevant buffer-view bounds. The inspector does not decode vertex buffers. Counts aggregate primitives across active mesh instances, so shared vertices can be counted more than once. `asset validate` runs the external Khronos Validator when available. `khronos: true` makes its absence inconclusive and blocks packaging.

| Profile fields | Semantics |
|---|---|
| required, roles | List of required names and a map of functional role to exact object name. Both require one active node per name. Lists below use actual names. |
| parents, unique_names | Map of child to required direct parent. Named meshes are required. Duplicate mesh names fail by default. |
| min_triangles, max_triangles | Inclusive bounds over rendered primitives, minimum one triangle. |
| materials, textures, uv, color | Assigned material and UV0 default to required. Enable textures to require a base-color texture on every primitive. Check its referenced UV set. Enable color to require COLOR_0. |
| embedded, min_images, skins, clip_count | Buffer-view images required by default. Disabling embedded permits data images. External image references remain unsupported. Optional image minimum and exact skin and clip counts. |
| geometry | Evaluate in Blender to check world-space mesh vertices, initial degenerate faces and active UVs. Enable explicitly for static assets. |
| fixed, moving, targets | Named fixed and moving lists assert observed displacement. Targets require direct channels. An inherited transformation can move a component without directly targeting it. |
| loop, tolerance, min_motion | Loop checks first-to-last displacement. Animation validation defaults loop to true. Default tolerance is 0.0001 Blender units and min_motion defaults to tolerance. |
| fps, samples | GLB scene frame rate from 1 to 240, default 30. Uniform samples from 2 to 1,001, default 9. Both endpoints are included. Static geometry receives a single sample. |
| travel, distances_m | Require one positive loop_meters extra. Optional signed distances add sample positions using wraparound modulo that period. The report lists each distance and its mapped frame. |
| mounts | Check an object origin relative to its base in Blender local coordinates, using an expected XYZ offset and distance tolerance. |
| pairs | Test named mesh surfaces at sampled frames. An overlap is a failure unless allow_contact is true. Optional min_gap and max_gap apply separately. |
| bake | Preparation-only rigid rotation recipe. See below. |

Example mount, contact exception and signed travel sample settings for a model carrying a travel period.

```json
{
  "roles": {"pivot": "Rotor"},
  "fixed": ["Stand"],
  "moving": ["Rotor"],
  "targets": ["Rotor"],
  "mounts": [{"base":"Stand","object":"Rotor","offset":[0,0,0.5],"tolerance":0.001}],
  "pairs": [{"a":"Rotor","b":"Stop","allow_contact":true}],
  "samples": 17,
  "distances_m": [-0.25, 0, 0.25]
}
```

The independent [rotor profile](../examples/rotor.json) instead checks a strictly separated pair. To allow contact, remove its positive min_gap as well as enabling allow_contact. That exception permits **all surface intersections in the selected pair**. Never use it to imply a bounded penetration depth.

### Evaluated motion and limits

The worker imports into an empty Blender scene. It evaluates a single clip over the imported action range. Mesh tracking compares corresponding evaluated vertices in world coordinates. For named non-mesh objects it uses matrix row differences. Node origin offsets use the inverse base transform. Use Blender axes after glTF conversion, ensure stable topology, and set tolerances appropriate to the asset scale. A changing vertex order can invalidate the comparison. Bone names that import as pose bones rather than objects may be inconclusive for spatial checks.

Motion checks sample a finite set of poses. A fast wheel can alias at repeated angular positions. Increase sampling and add nonuniform distance samples. Surfaces are tested through Blender BVH overlap queries. Gap measurements use the minimum bidirectional vertex-to-surface distance, with zero for intersecting surfaces. They can miss edge-to-edge minima, enclosure, thin features and collisions between frames. There is no continuous collision guarantee. Imported GLBs with multiple clips require separate exports for evaluation. Material policy checks cover assignments and common base-color paths. Visual appearance, texture artwork, extension-only materials, collision volumes, tangent quality and Godot runtime parity still need review.

### Preparation

The input may be a trusted .blend or supported GLB. The worker uses Blender's glTF exporter in a separate background process. It restores neither UI settings nor state into the author's open application. A temporary GLB is promoted only after validation, triangle-count and mesh-name comparisons. Existing GLB animation target names are checked for loss. A profile enables post-export pose checks. Scene export can change interpolation, clip boundaries, modifiers, vertex layout or unrelated channels. Review the generated copy before adoption.

[The bake example](../examples/bake.json) adds sinusoidal local yaw. To spin a wheel, replace its bake list with the following recipe and adapt object names.

```json
[{"object":"Rotor","axis":"Y","turns":1,"frames":30,"period_m":3.0}]
```

Use either integer turns or sweep_deg about a local X, Y or Z axis. Supply one common loop length from 2 to 3,600 frames. Targets must be unconstrained and unanimated. A period belongs on one object only. Skinned track motion can be inspected on imported meshes. Generating new track paths, link groups, skin weights or gameplay controls remains outside this version.

## Recording and voice-bank workflow

Use [voice.json](../examples/voice.json) as a starting point. Supply local recordings and rights-cleared slot mappings. `root` selects the takes directory relative to the manifest. Each row in `takes` specifies a WAV file relative to that directory, output bank relative to the generated banks folder, start in seconds and duration in seconds. Optional id and text fields are ignored by conversion. One path can serve multiple slots. The shortest slot sets the duration cap. Different paths with identical PCM and format fail as duplicates.

| Setting | Default and limit |
|---|---|
| inputs | Accepted source sample rates, default 44100 and 48000 Hz |
| rate | Output sample rate, default 48000 Hz, range 8000–96000 |
| channels | Mono input and output, PCM 16 or 24 bit input |
| min_duration | 0.03 seconds, configurable down to 0.001 |
| max_tempo | 1.25, configurable from 1 to 2 |
| gain | Linear gain 1, configurable from 0.01 to 8 |

Use lowercase ASCII letters, digits, underscores, hyphens and subdirectories. Use .wav and .ogg extensions. Slots cannot overlap or extend past one hour per bank. Missing, invalid and truncated files fail. Extra files, unusually short takes and allowable tempo changes generate warnings. The preflight counts usable inputs. Conversion separately rejects silence, clipping and audible overruns using peak thresholds. These thresholds cannot establish intelligibility, absence of noise or perceived loudness.

FFmpeg resamples to mono signed 16-bit PCM, applies gain and tempo when needed, and encodes Ogg Vorbis at quality 5. Each file is rendered once per invocation and can feed several timed slots. The assembler inserts silence for gaps, pads the last slot and verifies the encoded stream can be decoded. It never replaces game audio or generates a loader. The output index records files for the latest successful invocation. Unrelated or older files can remain on disk. Use only indexed artifacts. A failed operation must never be treated as a successful refresh. The input mapping determines coverage. No inference about game playback frequency is made.

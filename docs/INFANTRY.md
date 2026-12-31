# Infantry authoring in Blender

Use this optional preset for adult humanoids on the 22-joint rig. It is an art target based on a fitted winter uniform, not an engine limit. Keep different skeletons and proportions on their own presets.

| Measurement in neutral T-pose | Target |
| --- | --- |
| Units and origin | metres, soles at Z = 0, centred on pelvis in XY |
| Height including headgear | 1.82–1.85 m typical, accept 1.79–1.90 m |
| Fingertip span | 1.818 m typical, accept 1.76–1.86 m |
| Shoulder pivots | Z 1.447 m, X ±0.205 m, accept Z 1.43–1.46 m |
| Hip pivot | Z 0.959 m |
| Winter coat alone at Z 1.10 m | about 0.385 m wide × 0.314 m deep |
| Full depth with belt kit | typically 0.46–0.50 m, allow extra for a backpack |
| Triangles per equipped soldier, excluding weapon | reference 30,368–36,360, budget 38,000, no minimum |
| Export | neutral GLB, one skin, normalized weights, UV, embedded colour, normal and ORM, aim for a single 2048² atlas |

Preserve folds, keep armour separate from the body and follow the approved costume. Avoid inherited pads, inflated waists and oversized boots. Measure the uniform independently of bags. Fit new heads to the shared neck and helmet anchors.

## Small batch workflow

Build one rig and one atlas in a single background Blender run. For each outfit list the common meshes and its own accessories. Before posing, update the view layer and call [measure_variants](../examples/infantry_batch.py) once with the rig and a dictionary mapping outfit names to mesh lists. Measurements use base geometry in metres, Blender XYZ and rest bones. Apply geometry modifiers first. Shared objects are measured once. Override the bounds for another body type.

Export each selection with the armature. Link common mesh data for the group scene. Render one lineup at a common scale. Revisit only an affected component if needed. Avoid reimporting each outfit, separate renders per outfit and launching the game for a fit change. Use [infantry.json](../examples/infantry.json) as the optional asset validation profile on delivery. Check animation separately after rig changes.

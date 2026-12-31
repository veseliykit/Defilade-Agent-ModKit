---
name: blender-game-art
description: Use for Blender or bpy game art, reference-driven hard-surface modeling, modular environments, UVs, PBR materials, skeletal animation, LODs, collisions and GLB export to Godot or Defilade ModKit. Also works with Blender alone.
---

# Blender game art

Start from the author's source, photographs, gameplay camera and physical anchors. Inspect the existing model before building. Keep native assets, material slots, attachment names, pivots, collision conventions and script-facing paths unless the task calls for changing them. Work on a versioned copy. Keep proprietary inputs local.

## Pick the shortest useful loop

* With ModKit set MODKIT_TASK. Use `modkit blender inspect FILE --root ROOT --brief` first. Use relative asset paths. For known edits check the local BLENDER.md recipe schema and batch jobs. Keep full reports on disk. Use compare BEFORE AFTER with matching views and frames. Restrict changes to approved outputs.
* For detailed modeling or rig work use Blender in background with a reviewed bpy script, factory startup, disabled autoexec and --python-exit-code 1. Locate Blender via MODKIT_BLENDER, the checkout's .runtime/blender.txt or PATH. Query bpy.app.version and RNA operator properties on version differences. Prefer data API, explicitly set active object, mode and selection before operators. Leave interactive sessions untouched.
* Run the bundled audit on trusted local files. Resolve scripts relative to this skill. For a GLB run `blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/audit.py -- model.glb`. For a blend pass the file before --python and omit the trailing arguments. Read the GAME_ART line. Counts describe the current evaluated frame. Weight counts use source vertices. Open boundaries can be deliberate and UV splits can inflate them. Inspect flagged objects before changing topology. A report alone does not establish animation or visual quality.

## Build the asset

1. Measure using world-space bounds and at least two known anchors, such as a human and a doorway. Define units, axis, pivot, snap distances and camera range. For modular pieces test paired seams, corner modules and clearances with the actual collision envelope. Distinguish visual shell, walkable surface and occluders. Use blockouts only for layout or collisions unless requested.
2. Establish silhouette, construction and load-bearing structure. Use profiles swept along curves for shaped sections, bevels sized in scene units, instanced trim and fasteners, recessed joints and believable end caps. Make repetition adjustable via linked meshes, arrays or Geometry Nodes. Check normals, smooth shading, bevel intersections and negative transforms. Realize instances on an export copy only where the target requires it.
3. Lay out seams away from focal surfaces. Match texel density, maintain padding at target mip sizes, check stretch and unintended overlap. Reuse trim sheets and materials. Use Principled BSDF with sRGB base color, non-color data maps and tangent normals. Bake unsupported procedural details on a copy. Inspect glTF metallic/roughness channel packing, missing images and alpha mode. Put wear where contacts, joints and water justify it.
4. For rigs preserve rest transforms and bone naming. Check deform weights, joint bending, socket matrices and root motion against the reference. Do not apply transforms blindly to skinned objects. For climb or weapon work match hand/foot contacts and attachment switches at entry, midpoint and exit. Bake constraints on a copy and verify clips after reimport.
5. Budget triangles, material splits, texture memory and draw calls at the actual camera distance. Preserve perimeter vertices, UV seams, sockets, deform loops and collision clearances across LODs. Compare a near and a tactical view with identical camera and lighting. Keep authored modifiers editable.
6. Export selected approved objects to a new GLB. Verify the round trip in a clean process for dimensions, axes, hierarchy, clips and materials. Use the existing Godot adapter for engine-specific questions only. Report changed files, measured deltas, visual evidence and anything unverified. Never substitute a rendered preview for a playable test.

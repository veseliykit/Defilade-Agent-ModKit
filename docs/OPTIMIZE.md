# Static optimization

The optimize commands target reusable, rigid scenery. Test on a trusted local GLB. Use a separate workspace for an indexed external release. These commands create review candidates under .modkit. They never deploy an asset.

## Check the budget

```powershell
modkit optimize audit $asset --root $root --copies 144 --budget 2500000 --report
```

The audit sums triangle-list primitives for each mesh node in the GLB and counts shared mesh resources separately. It includes all declared nodes, including inactive nodes, so it is a conservative inventory. Surface count is a structural measure. The renderer determines actual draws and visibility. Unsupported features are reported under static_blocker. Audit accepts more inputs than the optimizer.

## Generate distance tiers

```powershell
modkit optimize lod $asset --root $root --ratios 0.6,0.3 --distances 35,62 --minimum 250 --dry-run
modkit optimize lod $asset --root $root --ratios 0.6,0.3 --distances 35,62 --minimum 250 --report
$lod = (Get-Content "$root/.modkit/reports/optimize-lod.json" -Raw | ConvertFrom-Json).metrics.output
```

Limit the operation to explicit named mesh nodes using --objects PartA,PartB. Otherwise only nodes with at least the minimum triangle count are selected. Each level starts from the original mesh. Up to four strictly decreasing ratios correspond to strictly increasing distances in scene units. The Blender batch verifies output structure, object retention, triangle reduction and content digests. A subsequent run can reuse files whose inputs and worker fingerprints still match. Use --fresh after changing an external dependency. The manifest binds the outputs to the original digest. Do not mix files between manifests.

Use one plain static scene with unique mesh node names. Rigged parts, animations, blend shapes, transparent blending and required extensions are outside this pipeline. A model driven by an external script can still look static in a GLB. Use its frozen geometry only for a test. Keep its dynamic version separate. Check seams, silhouette and materials at the intended distance.

## Compare actual rendering

Run inside an isolated session with the preview unloaded and event tracing stopped. Begin with batching alone. Then add the reviewed levels.

```powershell
modkit session start --root $root --game $game
try {
    modkit optimize trial $asset --root $root --copies 144 --cell 96 --name batch --report
    modkit optimize trial $asset --root $root --copies 144 --cell 96 --lod $lod --name tiers --max-change 0.04 --report
} finally {
    modkit session stop --root $root
}
```

Named PNG pairs are in .modkit/godot/live. Copy the full report before the next trial to retain both. The private 768 by 768 viewport uses the same lights, transforms, camera and placement for both runs. First the trial duplicates one cached prototype per placement. Then it builds a MultiMesh per cell, level and mesh part. Visibility is evaluated for a fixed test observer on the positive Z axis. The observer is separate from the framing camera so the grid stays visible. Its coordinate appears in trial.optimized_stats. Use --centered to put the grid origin at a cell center. The default puts it at a corner.

The first capture and warm-up lie outside the timed interval. Each comparison reports median round times and viewport counters. Whole-frame timings include the rest of the host. A larger draw count produces a warning. A failed image threshold returns exit 1. The visual test measures the share of pixels sampled every two pixels in each direction where a channel differs by more than 0.04. A single view cannot certify all angles or rule out visible popping. Repeat with representative distances and inspect the paired images before using an optimization.

## Using static_cells.gd

The helper in modkit/static_cells.gd is independent of the command loop. Instantiate one helper per prototype family. Use cached(api, path, sha256) for a detached rigid template, or supply your own detached Node3D roots. File cache entries are keyed by content. Build accepts the parent, templates in highest-detail-first order, switching distances, an array of placement dictionaries, cell size and an optional centered flag. Placement fields are layer and transform. An XZ cell never spans layers. Update accepts a world observer and a layer allowlist. It switches whole cells and returns instance counts per tier. An empty allowlist hides all cells. Clear removes the batches. Release frees detached prototypes. Call both when leaving the scene.

```gdscript
var cells = api.load_script("static_cells.gd").new()
var poses = [{"layer":"platform","transform":Transform3D.IDENTITY}]
if cells.build(parent, [near_model, far_model], [35.0], poses, 24.0):
    cells.update(camera.global_position, ["platform"])
```

This helper handles visible rigid MeshInstance3D geometry with shared mesh resources. It retains layer masks, shadow casting and material overrides at the node level. It rejects scripted hierarchies, per-surface overrides and non-mesh children except plain Node3D. Check lighting, culling and material settings yourself. Commands do not merge texture atlases, bake collisions, update AI or rewrite the installed game. All levels remain allocated. Approaching a distance boundary can switch a whole cell at once.

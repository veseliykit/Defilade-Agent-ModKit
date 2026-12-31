"""Compact read-only mesh and skin diagnostics, run inside background Blender."""
import json
import sys
from pathlib import Path

import bmesh
import bpy


def inspect(obj, graph):
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.to_mesh()
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.transform(evaluated.matrix_world)
        stats = dict(tris=len(mesh.loop_triangles), boundary=sum(e.is_boundary for e in bm.edges),
                     bad_edges=sum(not e.is_boundary and not e.is_manifold for e in bm.edges),
                     tiny=sum(f.calc_area() < 1e-10 for f in bm.faces),
                     missing_uv=int(bool(bm.faces) and not mesh.uv_layers),
                     missing_material=int(not mesh.materials or any(
                         f.material_index >= len(mesh.materials) or
                         mesh.materials[f.material_index] is None for f in bm.faces)),
                     mirrored=int(evaluated.matrix_world.to_3x3().determinant() < 0))
    finally:
        bm.free()
        evaluated.to_mesh_clear()
    rig = obj.find_armature()
    if rig:
        deform = {b.name for b in rig.data.bones if b.use_deform}
        groups = {g.index for g in obj.vertex_groups if g.name in deform}
        stats.update(unweighted=0, over_four=0, non_unit=0)
        for vertex in obj.data.vertices:
            weights = [g.weight for g in vertex.groups if g.group in groups and g.weight > 1e-6]
            stats["unweighted"] += not weights
            stats["over_four"] += len(weights) > 4
            stats["non_unit"] += bool(weights) and abs(sum(weights) - 1) > .001
    return stats


def main():
    if not bpy.app.background:
        raise RuntimeError("Run in a separate background process")
    if "--" in sys.argv:
        source, = sys.argv[sys.argv.index("--") + 1:]
        path = Path(source).resolve(strict=True)
        if path.suffix.lower() != ".glb" or bpy.data.filepath:
            raise ValueError("Provide one GLB in a clean session")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if "FINISHED" not in bpy.ops.import_scene.gltf(filepath=str(path)):
            raise ValueError("Import failed")
    elif not bpy.data.filepath:
        raise ValueError("Provide a blend or GLB")
    graph = bpy.context.evaluated_depsgraph_get()
    rows = {o.name: inspect(o, graph) for o in bpy.context.scene.objects if o.type == "MESH"}
    if not rows:
        raise ValueError("No mesh objects in active scene")
    totals = {k: sum(row.get(k, 0) for row in rows.values()) for k in set().union(*rows.values())}
    def rank(name):
        return sum(v for k, v in rows[name].items() if k not in ("tris", "boundary"))
    flagged = [name for name in sorted(rows, key=rank, reverse=True) if rank(name)]
    print("GAME_ART", json.dumps(dict(meshes=len(rows), totals=totals, flagged=len(flagged),
                                      examples={name: rows[name] for name in flagged[:3]}),
                                 sort_keys=True))


if __name__ == "__main__":
    main()

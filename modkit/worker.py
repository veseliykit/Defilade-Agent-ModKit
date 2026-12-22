"""Run only in Blender's background Python. Input and output are private JSON files."""
import json
import math
from pathlib import Path
import sys
import bpy
import numpy as np
from mathutils import Vector, Quaternion
from mathutils.bvhtree import BVHTree


def bake(scene, objects, recipes, fps):
    # Rigid T07 subset. Preserve the authored local base rotation.
    end = int(recipes[0]["frames"])
    if not 2 <= end <= 3600:
        raise ValueError("invalid loop length")
    scene.frame_start, scene.frame_end = 0, end
    scene.render.fps = fps
    scene.render.fps_base = 1
    scene.frame_set(0)
    for recipe in recipes:
        obj = objects[recipe["object"]]
        if (obj.animation_data or recipe["frames"] != end or obj.constraints
                or set(recipe) - {"object", "frames", "axis", "turns", "sweep_deg", "period_m"}):
            raise ValueError("expected unconstrained static object and common frame count")
        wheel = "turns" in recipe
        if wheel == ("sweep_deg" in recipe):
            raise ValueError("choose turns or sweep_deg")
        if wheel and (type(recipe["turns"]) is not int or abs(recipe["turns"]) >= end / 2):
            raise ValueError("wheel rotation undersampled")
        axis = Vector(tuple(int(recipe["axis"] == a) for a in "XYZ")).normalized()
        if not axis.length:
            raise ValueError("use X, Y or Z")
        if "period_m" in recipe:
            obj["loop_meters"] = float(recipe["period_m"])
        initial = obj.matrix_basis.to_quaternion()
        obj.rotation_mode = "QUATERNION"
        for frame in range(end + 1):
            t = math.tau * frame / end
            angle = recipe["turns"] * t if wheel else math.radians(recipe["sweep_deg"]) * math.sin(t)
            obj.rotation_quaternion = initial @ Quaternion(axis, angle)
            obj.keyframe_insert(data_path="rotation_quaternion", frame=frame)
    scene.frame_set(0)


def execute(req):
    p, dest = req["profile"], req["dest"]
    source = req["source"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    fps = p.get("fps", 30)
    if source.lower().endswith(".blend"):
        bpy.ops.wm.open_mainfile(filepath=source, load_ui=False, use_scripts=False)
    else:
        bpy.context.scene.render.fps = fps
        bpy.ops.import_scene.gltf(filepath=source, merge_vertices=False, disable_bone_shape=True)
    scene = bpy.context.scene
    objs = {o.name: o for o in scene.objects}
    meshes = {n: o for n, o in objs.items() if o.type == "MESH"}
    if dest and p.get("bake"):
        bake(scene, objs, p["bake"], fps)
    if dest:
        scene.frame_set(scene.frame_start)
        total = 0
        for o in meshes.values():
            evaluated = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
            total += len(evaluated.data.loop_triangles)
        bpy.ops.export_scene.gltf(filepath=dest, export_format="GLB", export_yup=True,
                                  export_animations=True, export_animation_mode="SCENE",
                                  export_anim_scene_split_object=False, export_frame_range=True,
                                  export_force_sampling=True, export_extras=True, export_skins=True,
                                  export_cameras=False, export_lights=False)
        return dict(metrics={"triangles": total}, details={"meshes": sorted(meshes),
                    "authored_animation": any(o.animation_data and o.animation_data.action
                                              for o in objs.values())}, issues=[])

    actions = [a.frame_range for a in bpy.data.actions]
    first = min((a[0] for a in actions), default=0.0)
    last = max((a[1] for a in actions), default=0.0)
    n = p.get("samples", 9) if last > first else 1
    frames = np.linspace(first, last, n).tolist()
    # T08 signed travel wraps into one clip period. Always keep both endpoints.
    distance_frames = [[d, first + (last-first) * ((d % p["_period"]) / p["_period"])]
                       for d in p.get("distances_m", [])]
    frames = sorted(set(frames + [f for _, f in distance_frames]))
    n = len(frames)
    tol = p.get("tolerance", 0.0001)
    issues, events, emitted = [], [], set()

    def flag(rule, name, want, seen, frame=None, status="failed"):
        events.append([rule, name, frame, seen])
        if (rule, name) in emitted:
            return
        emitted.add((rule, name))
        issues.append(dict(code=rule, obj=name, expected=want, observed=seen, status=status,
                           measurements={"frame": frame} if frame is not None else {}))

    if not meshes:
        flag("geometry.empty", None, "mesh", None)
    if (p.get("fixed") or p.get("moving") or p.get("targets") or p.get("travel") or distance_frames or p.get("loop")) and n == 1:
        flag("animation.range", None, "nonzero interval", first, status="inconclusive")
    selected = set(meshes)
    selected.update(p.get("fixed", []) + p.get("moving", []))
    required = selected.copy()
    for pair in p.get("pairs", []):
        required.update([pair["a"], pair["b"]])
        for name in (pair["a"], pair["b"]):
            if name not in meshes:
                flag("pair.mesh", name, "evaluated mesh", None, status="inconclusive")
    for item in p.get("mounts", []):
        required.update([item["object"], item["base"]])
    for name in sorted(required - set(objs)):
        flag("import.name", name, "present after import", None, status="inconclusive")
    if issues:
        return dict(metrics={"samples": 0}, issues=issues, details={})
    start, movement, closure, gaps = {}, {}, {}, {}
    for index, frame in enumerate(frames):
        scene.frame_set(math.floor(frame), subframe=frame - math.floor(frame))
        deps = bpy.context.evaluated_depsgraph_get()
        points, trees = {}, {}
        evaluated = {name: objs[name].evaluated_get(deps) for name in required}
        for name in sorted(selected):
            o = evaluated[name]
            mat = np.array(o.matrix_world)
            if name in meshes:
                mesh = o.data
                v = np.empty(3 * len(mesh.vertices), np.float32)
                mesh.vertices.foreach_get("co", v)
                coords = v.reshape(-1, 3) @ mat[:3, :3].T + mat[:3, 3]
                if not coords.size or not np.isfinite(coords).all():
                    flag("geometry.finite", name, "finite coordinates", False, frame)
                    continue
                points[name] = coords
                if index == 0:
                    if any(face.area <= 1e-12 for face in mesh.polygons):
                        flag("geometry.degenerate", name, "positive face areas", "zero area", frame)
                    if p.get("uv", True):
                        uv = mesh.uv_layers.active
                        if not uv or any(not math.isfinite(x) for l in uv.data for x in l.uv):
                            flag("geometry.uv", name, "finite UVs", False, frame)
            else:
                coords = mat
            if index == 0:
                start[name] = coords
            if name not in start or start[name].shape != coords.shape:
                flag("geometry.topology", name, "stable vertex count", len(coords), frame, "inconclusive")
                continue
            delta = float(np.linalg.norm(coords - start[name], axis=1).max())
            movement[name] = max(movement.get(name, 0), delta)
            if delta > tol and name in p.get("fixed", []):
                flag("animation.drift", name, tol, delta, frame)
            if index == n - 1:
                closure[name] = delta
                if p.get("loop") and delta > tol:
                    flag("animation.loop", name, tol, delta, frame)
        for m in p.get("mounts", []):
            base = evaluated[m["base"]].matrix_world
            pos = base.inverted() @ evaluated[m["object"]].matrix_world.translation
            error = (pos - Vector(m["offset"])).length
            if error > m["tolerance"]:
                flag("attachment.offset", m["object"], m["offset"], list(pos), frame)

        def tree(name):
            if name not in trees:
                polys = [tuple(f.vertices) for f in evaluated[name].data.polygons]
                trees[name] = BVHTree.FromPolygons(points[name].tolist(), polys)
            return trees[name]

        for pair in p.get("pairs", []):
            a, b = pair["a"], pair["b"]
            label = a + "/" + b
            if a not in points or b not in points:
                continue
            hits = tree(a).overlap(tree(b))
            if hits and not pair.get("allow_contact"):
                flag("attachment.collision", label, 0, len(hits), frame)
            if "min_gap" in pair or "max_gap" in pair:
                distances = (tree(y).find_nearest(Vector(v))[3] for x, y in ((a, b), (b, a))
                             for v in points[x])
                gap = 0 if hits else min((d for d in distances if d is not None), default=None)
                gaps.setdefault(label, []).append(gap)
                if gap is None:
                    flag("attachment.no_sample", label, "distance", None, frame, "inconclusive")
                elif gap < pair.get("min_gap", 0) or gap > pair.get("max_gap", math.inf):
                    flag("attachment.gap", label, [pair.get("min_gap", 0), pair.get("max_gap")], gap, frame)
    threshold = p.get("min_motion", tol)
    for name in p.get("moving", []):
        if movement.get(name, 0) <= threshold:
            flag("animation.stationary", name, threshold, movement.get(name))
    moving = sorted(k for k in movement if movement[k] > tol)
    fixed = sorted(set(movement) - set(moving))
    metrics = dict(samples=n, travel_samples=len(distance_frames), interval=[first, last], fixed=len(fixed), moving=len(moving),
                   loop_gap=max(closure.values(), default=None),
                   limits="Sampled poses only. BVH surface overlap and vertex distances can miss contacts.")
    details = dict(frames=frames, distance_frames=distance_frames, moving=moving, fixed=fixed, displacement=movement,
                   loop_error=closure, events=events, gaps=gaps)
    return dict(metrics=metrics, issues=issues, details=details)


if __name__ == "__main__":
    request, response = sys.argv[-2:]
    Path(response).write_text(json.dumps(execute(json.loads(Path(request).read_text(encoding="utf-8"))),
                                         allow_nan=False), encoding="utf-8")

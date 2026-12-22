"""Metadata preflight, Khronos adapter and optional evaluated scene checks."""
import sys
import os
from pathlib import Path
import struct
import subprocess
import tempfile
from .core import (need, finite, read, decode, compact, tool, result, issue, blocked,
                   inside, save, digest)

RULES = {"required", "fixed", "moving", "targets", "parents", "roles", "loop", "tolerance",
         "min_motion", "samples", "fps", "pairs", "mounts", "max_triangles", "min_triangles",
         "uv", "materials", "textures", "embedded", "khronos", "clip_count", "travel",
         "geometry", "distances_m", "bake", "min_images", "skins", "unique_names", "color"}
NODE_CHECK = """
const fs=require('fs');
const v=require(process.argv[1]);
if(process.argv[2]) v.validateBytes(fs.readFileSync(process.argv[2]),
 {format:'glb',maxIssues:200,writeTimestamp:false}).then(r=>console.log(JSON.stringify(r.issues)))
 .catch(()=>process.exit(1));
else console.log(v.version());
"""


def validator(args=()):
    if not tool("node"):
        return None
    local = Path(sys.prefix)/"node_modules"/"gltf-validator"
    module = os.getenv("MODKIT_VALIDATOR_MODULE", str(local) if local.is_dir() else "gltf-validator")
    proc = subprocess.run([tool("node"), "-e", NODE_CHECK, module, *args], timeout=120,
                          capture_output=True, cwd=Path(__file__).parent)
    if proc.returncode:
        if b"Cannot find module" in proc.stderr:
            return None
        raise RuntimeError("Khronos Validator invocation failed")
    return decode(proc.stdout) if args else proc.stdout.decode().strip()


def load_glb(path):
    size = path.stat().st_size
    with path.open("rb") as f:
        magic, version, length, n, kind = struct.unpack("<4sIII4s", f.read(20))
        need((magic, version, length, kind) == (b"glTF", 2, size, b"JSON"), "invalid GLB header")
        need(0 < n <= min(size - 20, 64 << 20) and n % 4 == 0, "invalid JSON chunk length")
        doc = decode(f.read(n))
        need(doc["asset"]["version"] == "2.0", "glTF 2.0 required")
        need(len(doc["buffers"]) == 1 and "uri" not in doc["buffers"][0], "embedded buffer required")
        length, tag = struct.unpack("<I4s", f.read(8))
        actual = doc["buffers"][0]["byteLength"]
        need(tag == b"BIN\0" and length % 4 == 0 and length + f.tell() == size
             and 0 <= length - actual <= 3, "invalid BIN length")
        for view in doc.get("bufferViews", []):
            off, count = view.get("byteOffset", 0), view["byteLength"]
            need(view["buffer"] == 0 and 0 <= off < off + count <= actual, "buffer view outside BIN")
        for image in doc.get("images", []):
            need("uri" not in image or image["uri"].startswith("data:image/"), "external image URI")
        return doc


def at(items, i):
    need(type(i) is int and 0 <= i < len(items), "invalid index")
    return items[i]


def profile(p):
    need(isinstance(p, dict) and set(p) <= RULES, "unknown asset profile field")
    for k in ("required", "fixed", "moving", "targets"):
        need(isinstance(p.get(k, []), list) and all(isinstance(s, str) and s for s in p.get(k, [])),
             "expected object names in " + k)
    for k in ("uv", "materials", "textures", "embedded", "loop", "travel", "geometry",
              "unique_names", "color", "khronos"):
        need(type(p.get(k, False)) is bool, "boolean required for " + k)
    for k in ("tolerance", "min_motion"):
        need(finite(p.get(k, 0)), "invalid " + k)
    for k in ("min_images", "skins", "min_triangles", "max_triangles", "clip_count", "fps", "samples"):
        if k in p:
            need(type(p[k]) is int and p[k] >= 0, "invalid " + k)
    need(2 <= p.get("samples", 9) <= 1001 and 1 <= p.get("fps", 30) <= 240, "invalid sampling")
    need(not set(p.get("fixed", [])) & set(p.get("moving", [])), "conflicting motion roles")
    for k in ("parents", "roles"):
        need(isinstance(p.get(k, {}), dict) and all(isinstance(x, str) and x
             for x in p.get(k, {}).values()), "invalid " + k)
    for pair in p.get("pairs", []):
        need(set(pair) <= {"a", "b", "allow_contact", "min_gap", "max_gap"}
             and pair["a"] != pair["b"] and type(pair.get("allow_contact", False)) is bool
             and all(finite(pair.get(k, 0)) for k in ("min_gap", "max_gap"))
             and pair.get("max_gap", float("inf")) >= pair.get("min_gap", 0), "invalid pair")
    for mount in p.get("mounts", []):
        need(set(mount) == {"object", "base", "offset", "tolerance"} and finite(mount["tolerance"])
             and len(mount["offset"]) == 3 and all(finite(n, -1e9) for n in mount["offset"]),
             "invalid mount")
    need(isinstance(p.get("bake", []), list), "invalid bake recipe")
    distances = p.get("distances_m", [])
    need(isinstance(distances, list) and len(distances) <= 256
         and all(finite(v, -1e9) and v <= 1e9 for v in distances), "invalid travel samples")
    for r in p.get("bake", []):
        need(set(r) <= {"object", "frames", "axis", "turns", "sweep_deg", "period_m"}
             and isinstance(r["object"], str) and r["axis"] in ("X","Y","Z")
             and type(r["frames"]) is int and 2 <= r["frames"] <= 3600
             and ("turns" in r) != ("sweep_deg" in r) and finite(r.get("period_m", 1), 1e-8)
             and finite(r.get("sweep_deg", 1), -360) and type(r.get("turns",1)) is int,
             "invalid rigid bake")
    return p


def motion(p):
    return any(p.get(k) for k in ("targets", "moving", "fixed", "loop", "travel", "distances_m"))


def metadata(doc, path, p, check, animate):
    nodes, meshes = doc["nodes"], doc.get("meshes", [])
    scenes = doc.get("scenes", [])
    todo = [(i, None) for i in at(scenes, doc.get("scene", 0))["nodes"]]
    parents = {}
    while todo:
        i, parent = todo.pop()
        need(i not in parents, "cycle or repeated node")
        parents[i] = parent
        todo.extend((c, i) for c in at(nodes, i).get("children", []))
    names = {i: nodes[i].get("name", "") for i in parents}
    counts = {}
    for name in names.values():
        counts[name] = counts.get(name, 0) + 1
    clips = doc.get("animations", [])
    images = doc.get("images", [])
    materials = doc.get("materials", [])
    targets, parts, errors = set(), [], []
    total = vertices = 0

    def rule(ok, key, obj, want, got):
        if check and not ok:
            errors.append(issue(key, path, obj, want, got))

    for i, name in names.items():
        node = nodes[i]
        if "mesh" not in node:
            continue
        mesh = at(meshes, node["mesh"])
        rule(name and (counts[name] == 1 or not p.get("unique_names", True)), "object.name",
             name or f"node[{i}]", "unique named mesh", counts[name])
        for prim in mesh["primitives"]:
            attrs = prim["attributes"]
            pos = at(doc["accessors"], attrs["POSITION"])
            v = pos["count"]
            need(v > 0 and pos["type"] == "VEC3", "invalid position accessor")
            indices = at(doc["accessors"], prim["indices"])["count"] if "indices" in prim else v
            need(prim.get("mode", 4) == 4 and indices > 0 and indices % 3 == 0, "triangle lists required")
            total += indices // 3
            vertices += v
            parts.append(dict(name=name, vertices=v, triangles=indices // 3, attributes=sorted(attrs),
                              material=prim.get("material")))
            if p.get("uv", True):
                rule("TEXCOORD_0" in attrs and at(doc["accessors"], attrs["TEXCOORD_0"])["count"] == v,
                     "geometry.uv", name, "UV0 for every vertex", list(attrs))
            if p.get("color"):
                rule("COLOR_0" in attrs, "geometry.color", name, "COLOR_0", list(attrs))
            if p.get("materials", True) or p.get("textures"):
                rule("material" in prim, "material.missing", name, "assigned", None)
            if "material" in prim:
                mat = at(materials, prim["material"])
                tex = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
                if p.get("textures"):
                    rule(tex is not None, "texture.missing", name, "base color image", None)
                if tex is not None:
                    source = at(doc["textures"], tex["index"])
                    at(images, source["source"])
                    key = "TEXCOORD_" + str(tex.get("texCoord", 0))
                    rule(key in attrs, "texture.uv", name, key, list(attrs))
    for image in images:
        if "bufferView" in image:
            at(doc["bufferViews"], image["bufferView"])
        elif p.get("embedded", True):
            rule(False, "texture.embedded", image.get("name"), "bufferView", "absent")
    for clip in clips:
        for ch in clip["channels"]:
            target = ch["target"]["node"]
            need(target in parents, "animation targets inactive node")
            targets.add(names[target])
    required = set(p.get("required", [])) | set(p.get("roles", {}).values())
    for k in ("fixed", "moving", "targets"):
        required.update(p.get(k, []))
    for pair in p.get("pairs", []):
        required.update((pair["a"], pair["b"]))
    for m in p.get("mounts", []):
        required.update((m["object"], m["base"]))
    for child, parent in p.get("parents", {}).items():
        required.update((child, parent))
        actual = [names.get(parents[i]) for i in names if names[i] == child]
        rule(actual == [parent], "object.parent", child, parent, actual)
    for name in sorted(required):
        rule(counts.get(name) == 1, "object.required", name, 1, counts.get(name, 0))
    for name in p.get("targets", []):
        rule(name in targets, "animation.target", name, "direct animation channel", "absent")
    for k, n in (("clip_count", len(clips)), ("skins", len(doc.get("skins", [])))):
        rule(k not in p or n == p[k], "export." + k, None, p.get(k), n)
    if check and (animate or motion(p)) and not targets:
        errors.append(issue("animation.empty", path, expected="animation channels", observed=0))
    rule(len(images) >= p.get("min_images", 0), "texture.count", None, p.get("min_images"), len(images))
    rule(total >= max(1, p.get("min_triangles", 1)), "geometry.minimum", None, p.get("min_triangles", 1), total)
    rule(total <= p.get("max_triangles", total), "geometry.maximum", None, p.get("max_triangles"), total)
    travel = [nodes[i].get("extras", {}).get("loop_meters") for i in names
              if isinstance(nodes[i].get("extras"), dict) and "loop_meters" in nodes[i]["extras"]]
    if p.get("travel") or p.get("distances_m"):
        rule(len(travel) == 1 and finite(travel[0], 1e-9), "animation.travel", None,
             "one positive loop_meters", travel)
    if animate and not targets and not check:
        errors.append(issue("animation.empty", path, expected="animation channels", observed=0,
                            status="skipped"))
    return result(dict(nodes=len(names), primitives=len(parts), vertices=vertices, triangles=total,
                       images=len(images), materials=len(materials), clips=len(clips), targets=len(targets),
                       period_m=travel[0] if travel and finite(travel[0]) else None),
                  errors, dict(objects=names, parts=parts, targets=sorted(targets),
                               roles=p.get("roles", {}), clips=[c.get("name") for c in clips]))


def blender(path, p, dest=None):
    if not tool("blender"):
        return result(issues=[issue("tool.blender", path, expected="Blender", status="inconclusive",
                                    action="Set MODKIT_BLENDER to the Blender executable")])
    with tempfile.TemporaryDirectory() as work:
        request, response = Path(work)/"in.json", Path(work)/"out.json"
        save(request, dict(source=str(path.resolve()), profile=p, dest=str(dest.resolve()) if dest else None))
        from .metrics import blender_started
        blender_started()
        proc = subprocess.run([tool("blender"), "--background", "--factory-startup", "--disable-autoexec",
                               "--python-exit-code", "7", "--python", str(Path(__file__).with_name("worker.py")),
                               "--", str(request), str(response)], cwd=work, capture_output=True, timeout=300)
        if proc.returncode or not response.is_file():
            return result(issues=[issue("blender.execution", path, expected=0, observed=proc.returncode,
                                        status="inconclusive", action="Review worker diagnostics with --report")],
                          details={"diagnostic": (proc.stdout + proc.stderr)[-3000:].decode(errors="replace")})
        r = read(response)
        r["issues"] = [issue(file=path, **row) for row in r["issues"]]
        return r


def asset(path, p, check=True, animate=False):
    profile(p)
    if path.suffix.lower() != ".glb":
        return result(issues=[issue("asset.type", path, expected=".glb", observed=path.suffix)])
    try:
        doc = load_glb(path)
        r = metadata(doc, path, p, check, animate)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, struct.error) as exc:
        return result(issues=[issue("glb.invalid", path, expected="supported self-contained GLB 2.0",
                                    observed=str(exc), action="Check the GLB header and export settings")])
    if not check:
        return r
    found = validator([str(path.resolve())])
    if found is None:
        r["metrics"]["khronos"] = "skipped"
        r["issues"].append(issue("tool.khronos", path, expected="gltf-validator",
                                 status="inconclusive" if p.get("khronos") else "warning",
                                 action="Install the optional Node validator for format validation"))
    else:
        r["details"]["khronos"] = found
        r["metrics"]["khronos"] = "failed" if found["numErrors"] else "warning" if found["numWarnings"] else "passed"
        if found["numErrors"] or found["numWarnings"]:
            r["issues"].append(issue("glb.khronos", path, expected=0,
                                     observed=[m["code"] for m in found["messages"] if m["severity"] <= 1][:4],
                                     status="failed" if found["numErrors"] else "warning",
                                     measurements={"errors": found["numErrors"], "warnings": found["numWarnings"]}))
    if animate and "loop" not in p:
        p = dict(p, loop=True)
    if not blocked(r) and (animate or motion(p) or p.get("pairs") or p.get("mounts") or p.get("geometry")):
        if len(doc.get("animations", [])) > 1:
            r["issues"].append(issue("animation.selection", path, expected="at most one clip for sampling",
                                     observed=len(doc["animations"]), status="inconclusive"))
        else:
            evaluated = blender(path, dict(p, _period=r["metrics"]["period_m"]))
            r["metrics"].update(evaluated["metrics"])
            r["details"]["evaluation"] = evaluated["details"]
            r["issues"].extend(evaluated["issues"])
    return r


def prepare(path, p, output_dir, dry):
    profile(p)
    need(path.suffix.lower() in (".blend", ".glb") and path.is_file(), "expected .blend or .glb")
    original = None
    if path.suffix.lower() == ".glb":
        original = asset(path, {}, check=False)
        if blocked(original):
            return original
        if original["metrics"]["clips"] > 1:
            return result(issues=[issue("export.multi_clip", path, expected="one clip or static scene",
                                        observed=original["metrics"]["clips"], status="inconclusive")])
    dest = inside(output_dir, "assets/" + path.stem + ".glb")
    need(path.resolve() != dest.resolve(), "refusing source overwrite")
    if dry:
        return result({"plan": str(dest), "dry_run": True, "validation": "skipped"})
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        candidate = Path(tmp)/dest.name
        before = blender(path, p, candidate)
        if blocked(before):
            return before
        after = asset(candidate, p)
        after["details"]["source"] = before["details"]
        for err in after["issues"]:
            err["file"] = str(path)
        if after["metrics"].get("triangles") != before["metrics"]["triangles"]:
            after["issues"].append(issue("export.triangles", path, expected=before["metrics"]["triangles"],
                                         observed=after["metrics"].get("triangles")))
        missing = sorted(set(before["details"]["meshes"]) - set(after["details"].get("objects", {}).values()))
        if missing:
            after["issues"].append(issue("export.mesh_names", path, expected="all mesh nodes", observed=missing))
        if before["details"].get("authored_animation") and not after["metrics"].get("clips"):
            after["issues"].append(issue("export.lost_clip", path, expected="animation", observed=None))
        if original and original["metrics"]["clips"]:
            lost = sorted(set(original["details"]["targets"]) - set(after["details"].get("targets", [])))
            if lost or not after["metrics"].get("clips"):
                after["issues"].append(issue("export.lost_targets", path, expected="preserved channels",
                                             observed=lost))
        if not blocked(after):
            after["metrics"].update(output=str(dest), sha256=digest(candidate))
            candidate.replace(dest)
        return after

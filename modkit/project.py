"""DefiladeSE adapter, dependency graph, incremental project checks and reproducible ZIP."""
from collections import Counter
import hashlib
import os
from pathlib import Path
import re
import tempfile
import zipfile
from .core import (need, read, relative, inside, files, digest, compact, issue, result,
                   blocked, save, atomic, tool, linked)
from .asset import asset, profile, validator
from . import impact
import sys

ID = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*")
SEMVER = re.compile(r"(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}"
                    r"(?:-(?:0|[1-9]\d*|\d*[A-Za-z-][\w-]*)(?:\.(?:0|[1-9]\d*|\d*[A-Za-z-][\w-]*))*)?"
                    r"(?:\+[\w-]+(?:\.[\w-]+)*)?", re.ASCII)
FIELDS = {"adapter","mod","files","profiles","assets","dependencies","generated","units","factions"}
FORBIDDEN = {".uid",".import",".bak",".blend1",".key",".pem",".pfx",".pyc",".log",".exe",".dll"}


def inventory(folder):
    names = [p.relative_to(folder).as_posix() for p in files(folder)]
    for name in names:
        relative(name)
    need(len(set(n.casefold() for n in names)) == len(names), "case-colliding paths")
    return sorted(names)


def init(root, mod, dry):
    path = inside(root, "modkit.json")
    need(not path.exists(), "configuration already exists")
    need(mod.startswith("mods/") and mod.count("/") == 1, "expected mods/<id>")
    folder = inside(root, mod)
    names = inventory(folder) if folder.exists() else ["mod.json", "main.gd"]
    cfg = dict(adapter="defiladese", mod=mod, files=names, profiles={"default":{}},
               assets={}, dependencies={}, generated={}, units={}, factions={})
    if not dry:
        root.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as f:
            import json
            json.dump(cfg, f, indent=2)
            f.write("\n")
    return result(dict(config=path.name, files=len(names), dry_run=dry))


def manifest(folder, issues, seen=(), visited=None):
    if visited is None:
        visited = set()
    name = folder.name
    path = folder / "mod.json"
    if name in seen:
        issues.append(issue("dependency.cycle", path, name, "acyclic", list(seen)))
        return {}
    if name in visited:
        return {}
    visited.add(name)
    if not path.is_file() or linked(path) or linked(folder):
        issues.append(issue("dependency.missing" if seen else "manifest.missing", path, name, "mod.json"))
        return {}
    try:
        m = read(path)
    except ValueError:
        issues.append(issue("manifest.json", path, expected="valid JSON object"))
        return {}
    for key, pattern in [("id", ID), ("version", SEMVER)]:
        value = m.get(key)
        if not isinstance(value, str) or not pattern.fullmatch(value) or (
                key == "id" and value != name) or (key == "version" and "_" in value):
            issues.append(issue("manifest." + key, path, key, name if key == "id" else "semver", value))
    if not isinstance(m.get("name"), str) or not m["name"].strip():
        issues.append(issue("manifest.name", path, "name", "nonempty name"))
    if type(m.get("priority", 100)) is not int:
        issues.append(issue("manifest.priority", path, "priority", "integer"))
    for key in ("author", "description", "short_name"):
        if key in m and not isinstance(m[key], str):
            issues.append(issue("manifest.type", path, key, "string"))
    for key in ("depends", "packs"):
        values = m.get(key, [])
        if (not isinstance(values, list) or not all(isinstance(v, str) and v for v in values)
                or len(values) != len(set(values))):
            issues.append(issue("manifest.list", path, key, "unique strings"))
            m[key] = []
    for dep in m.get("depends", []):
        if not ID.fullmatch(dep):
            issues.append(issue("dependency.id", path, dep, "snake_case"))
        else:
            manifest(folder.parent/dep, issues, seen+(name,), visited)
    for label, item, suffixes in [("entry", m.get("entry", "main.gd"), (".gd",)),
                                  ("patches", m.get("patches", ""), (".json",))] + [
                                      ("packs", v, (".pck", ".zip")) for v in m.get("packs", [])]:
        if item == "":
            continue
        try:
            target = inside(folder, item)
            need(target.suffix.lower() in suffixes, "unexpected file type")
        except ValueError:
            issues.append(issue("manifest.path", path, label, list(suffixes), item))
            continue
        if not target.is_file() or not exact_path(folder, item):
            issues.append(issue("manifest.reference", path, label, item, "missing or wrong case"))
        elif label == "patches":
            try:
                read(target)
            except ValueError:
                issues.append(issue("manifest.patch_json", target, expected="JSON object"))
    return m


def exact_path(folder, name):
    for part in name.split("/"):
        if not any(child.name == part for child in folder.iterdir()):
            return False
        folder /= part
    return True


def load_config(root):
    cfg = read(inside(root, "modkit.json"))
    need(set(cfg) <= FIELDS and cfg["adapter"] == "defiladese", "invalid project configuration")
    need(cfg["mod"].startswith("mods/") and cfg["mod"].count("/") == 1, "use mods/<id>")
    inside(root, cfg["mod"])
    need(isinstance(cfg["files"], list) and cfg["files"] and
         len(cfg["files"]) == len(set(cfg["files"])), "expected a nonempty file allowlist")
    for n in cfg["files"]:
        relative(n)
    for key in FIELDS - {"adapter","mod","files"}:
        need(isinstance(cfg.get(key, {}), dict), key + " must be a mapping")
    for p in cfg.get("profiles", {}).values():
        profile(p)
    for key in ("dependencies", "generated", "units", "factions"):
        for n, items in cfg.get(key, {}).items():
            need(isinstance(items, list) and items and all(isinstance(x, str) and x for x in items),
                 "expected nonempty reference list for " + n)
    return cfg


def environment():
    h = hashlib.sha256()
    h.update(str(sys.version_info).encode())
    for name in ("core.py", "project.py", "worker.py", "asset.py", "impact.py"):
        h.update(Path(__file__).with_name(name).read_bytes())
    blender = tool("blender")
    if blender:
        s = Path(blender).stat()
        h.update(str((blender, s.st_size, s.st_mtime_ns)).encode())
    node = tool("node")
    if node:
        s = Path(node).stat()
        h.update(str((node,s.st_size,s.st_mtime_ns)).encode())
        local = Path(sys.prefix)/"node_modules"/"gltf-validator"
        module = Path(os.getenv("MODKIT_VALIDATOR_MODULE",str(local)))
        h.update(str(module).encode())
        if module.is_dir():
            for f in sorted(module.iterdir()):
                if f.is_file() and f.suffix in (".js",".mjs",".json",".cjs"):
                    h.update(f.name.encode())
                    h.update(f.read_bytes())
        elif module.is_file():
            h.update(module.read_bytes())
    h.update(str(validator()).encode())
    return h.hexdigest()


def verify_zip(path, expected):
    with zipfile.ZipFile(path) as z:
        need(sorted(z.namelist()) == sorted(expected), "archive entries changed")
        for name, sha in expected.items():
            h = hashlib.sha256()
            with z.open(name) as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b""):
                    h.update(chunk)
            need(h.hexdigest() == sha, "archive content changed: " + name)


def package(folder, hashed, m, out, data, dry):
    name = m["id"] + "-" + m["version"] + ".zip"
    target = inside(out, "release/" + name)
    expected = {"mods/" + m["id"] + "/" + k: v for k, v in hashed.items()}
    data["metrics"].update(archive=str(target), dry_run=dry)
    data["details"]["archive_files"] = expected
    if dry:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp)/name
        with zipfile.ZipFile(staged, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for n in sorted(hashed):
                item = zipfile.ZipInfo("mods/" + m["id"] + "/" + n, (1980,1,1,0,0,0))
                item.create_system, item.external_attr = 3, 0o100644 << 16
                z.writestr(item, inside(folder, n).read_bytes(), compress_type=zipfile.ZIP_DEFLATED,
                           compresslevel=6)
        verify_zip(staged, expected)
        sha = digest(staged)
        data["metrics"].update(sha256=sha, verified=len(expected))
        staged.replace(target)
        atomic(inside(out, "release/" + name + ".sha256"), (sha + "  " + name + "\n").encode())
        save(inside(out, "release/" + name + ".json"),
             dict(schema="1.0", sha256=sha, entries=expected, issues=data["issues"]))


def verify(root):
    cfg = load_config(root)
    folder = inside(root, cfg["mod"])
    errors = []
    m = manifest(folder, errors)
    if errors:
        return result(issues=errors)
    names = inventory(folder)
    need(names == sorted(cfg["files"]), "file allowlist differs")
    expected = {cfg["mod"] + "/" + n: digest(folder/n) for n in names}
    name = m["id"] + "-" + m["version"] + ".zip"
    target = inside(root, ".modkit/release/" + name)
    checksum = inside(root, ".modkit/release/" + name + ".sha256")
    try:
        verify_zip(target, expected)
        sha = digest(target)
        need(checksum.read_text().strip() == sha + "  " + name, "checksum differs")
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError) as exc:
        return result(issues=[issue("archive.integrity", target, expected="matching members and checksum",
                                    observed=type(exc).__name__)])
    return result(dict(verified=len(expected), sha256=sha))


def references(folder, names, cfg, errors):
    graph = {k:list(v) for k,v in cfg.get("dependencies", {}).items()}
    # Recognize simple literal mod-root paths only. Explicit edges cover dynamic scripts.
    for n in names:
        if n.endswith(".gd"):
            for ref in re.findall(r"""["']([a-zA-Z0-9_./ -]+\.(?:glb|png|ogg|wav|gd|bin|webp|json))["']""",
                                  (folder/n).read_text(encoding="utf-8-sig")):
                if ref in names and ref not in graph.get(n, []):
                    graph.setdefault(n, []).append(ref)
                elif ref not in names and (ref.startswith(("models/", "assets/", "audio/"))
                                             or ("/" not in ref and not ref.startswith("."))):
                    errors.append(issue("asset.literal", n, ref, "existing file", "missing"))
    for n, refs in graph.items():
        for ref in [n, *refs]:
            if relative(ref) not in names:
                errors.append(issue("asset.reference", n, ref, "declared file", "missing"))
    return graph


def project(root, mode, changed=False, dry=False, fast=False, focus=None):
    cfg = load_config(root)
    folder = inside(root, cfg["mod"])
    out = inside(root, ".modkit")
    if not folder.is_dir():
        return result(issues=[issue("project.folder", cfg["mod"], expected="existing mod folder")])
    names = inventory(folder)
    errors = []
    m = manifest(folder, errors)
    allowed = set(cfg["files"])
    for n in sorted(allowed - set(names)):
        errors.append(issue("file.missing", n, expected="required file"))
    for n in names:
        if n not in allowed or Path(n).suffix.lower() in FORBIDDEN or any(
                piece.startswith(".") or piece.lower() in {"credentials","secrets","__pycache__"}
                for piece in n.split("/")):
            errors.append(issue("file.excluded", n, expected="approved distributable file"))
    graph = references(folder, names, cfg, errors)
    for key, target in [("units", names), ("factions", cfg.get("units", {}))]:
        for label, refs in cfg.get(key, {}).items():
            for ref in refs:
                if ref not in target:
                    errors.append(issue("inventory.reference", label, ref, key, "unknown"))
    assets = cfg.get("assets", {})
    for n, key in assets.items():
        need(n.endswith(".glb") and key in cfg.get("profiles", {}), "unknown profile or unsupported asset")
        if n not in names:
            errors.append(issue("asset.missing", n, expected=key))
    cache = inside(out, "index.json")
    old = read(cache) if cache.exists() else {}
    need(not fast or changed, "--trust-stat requires --changed-only")
    hashes, stamps = {}, {}
    hits = 0
    for name in names:
        s = (folder/name).stat()
        stamps[name] = [s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_ino]
        if (changed and fast and name in old.get("hashes", {}) and
                old.get("stamps", {}).get(name) == stamps[name]):
            hashes[name] = old["hashes"][name]
            hits += 1
        else:
            hashes[name] = digest(folder/name)
    sources = {}
    for n, refs in cfg.get("generated", {}).items():
        if n not in names:
            errors.append(issue("generated.missing", n, expected="built asset"))
        for ref in refs:
            need(ref.split("/")[0].lower() != ".modkit", "cache cannot be an input")
            source = inside(root, ref)
            if not source.is_file():
                errors.append(issue("source.missing", ref, n, "authoring source"))
            else:
                sources[ref] = digest(source)
    previous = old.get("hashes", {})
    delta = {n for n in previous.keys() | hashes.keys() if hashes.get(n) != previous.get(n)}
    stale = {}
    for n, refs in cfg.get("generated", {}).items():
        source_key = hashlib.sha256(compact({ref:sources.get(ref) for ref in refs}).encode()).hexdigest()
        prior = old.get("source_keys", {}).get(n)
        if prior and source_key != prior and n not in delta:
            delta.add(n)
            errors.append(issue("generated.stale", n, expected="rebuilt after source change",
                                observed="same bytes", status="inconclusive",
                                action="Rebuild output or review and explicitly reset .modkit/index.json"))
            source_key = prior
        stale[n] = source_key
    topology = impact.snapshot(cfg, graph, names)
    changes = impact.analyze(old, topology, hashes, sources, delta,
                             [i["file"] for i in errors if i["code"] == "generated.stale"])
    affected = set(changes["affected"])
    glbs = [n for n in names if n.lower().endswith(".glb")]
    stats = dict(files=len(names), glbs=len(glbs), changed=len(delta), affected=len(affected),
                 units=len(cfg.get("units", {})), factions=len(cfg.get("factions", {})),
                 processed=0, reused=0, hash_reuse=hits)
    detail = dict(impact=changes, hashes=hashes, sources=sources, dependencies=graph, generated=cfg.get("generated", {}),
                  assets=assets, units=cfg.get("units", {}), factions=cfg.get("factions", {}),
                  depends=m.get("depends", []), changed=sorted(delta), affected=sorted(affected),
                  types=dict(Counter(Path(n).suffix for n in names)), checks={})
    data = result(stats, errors, detail)
    detail["mod"] = cfg["mod"]
    detail["stamps"] = stamps
    if mode == "impact":
        if focus:
            selected = relative(str(focus).replace("\\","/"))
            if selected.startswith(cfg["mod"]+"/"):
                selected = selected[len(cfg["mod"])+1:]
            scoped = impact.project_focus(detail,selected)
            detail["focus"] = scoped
            data["metrics"] = dict(file=selected,total=len(scoped['affected']),**impact.summary(scoped))
            return data
        data["metrics"] = dict(initial=changes["initial"], changed=len(delta),
                               counts={k:len(v) for k,v in changes.items() if v and isinstance(v,list)},
                               **impact.summary(changes))
        return data
    if mode == "inspect":
        stats["validation"] = "skipped"
        return data
    env = environment() if glbs else ""
    records = {}
    for n in glbs:
        p = cfg["profiles"][assets[n]] if n in assets else cfg.get("profiles", {}).get("default", {})
        key = hashlib.sha256(compact([env,hashes[n],p]).encode()).hexdigest()
        prev = old.get("records", {}).get(n, {})
        if (changed and n not in affected and isinstance(prev, dict) and prev.get("key") == key
                and prev.get("seal") == impact.seal(key,prev.get("data"))
                and not blocked(prev["data"])):
            check = prev["data"]
            stats["reused"] += 1
        else:
            check = asset(folder/n, p)
            stats["processed"] += 1
        records[n] = dict(key=key, data=check, seal=impact.seal(key,check))
        errors.extend(check["issues"])
        detail["checks"][n] = check
    for n in names:
        if (folder/n).stat().st_size == 0:
            errors.append(issue("file.empty", n, expected="nonempty payload file", observed=0))
    if mode == "build" and not blocked(data):
        package(folder, hashes, m, out, data, dry)
    if not dry:
        save(cache, dict(schema=2, hashes=hashes, stamps=stamps, source_keys=stale,
                         sources=sources, graph=topology, records=records))
    return data

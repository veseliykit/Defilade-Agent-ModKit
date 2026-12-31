"""Paired, offline checks on private copies of the 0.9.4 fixtures."""
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

from compare_toolkit import SCRIPT, ROOT

LOAD = '''import json, struct
from pathlib import Path
data = Path("examples/static.glb").read_bytes()
size = struct.unpack_from("<I", data, 12)[0]
g = json.loads(data[20:20+size])
'''
BUDGET = LOAD + '''def triangles(i):
    return sum(g["accessors"][p["indices"]]["count"] // 3
               for p in g["meshes"][i]["primitives"])
nodes = [n["mesh"] for n in g["nodes"] if "mesh" in n]
print(json.dumps(dict(mesh_nodes=len(nodes), unique_meshes=len(set(nodes)),
                      total=10 * sum(map(triangles, nodes)))))
'''
VOICE = '''import json, wave
from pathlib import Path
p = Path("examples")
bank = json.loads((p / "voice.json").read_text())
duration = 0
for take in bank["takes"]:
    with wave.open(str(p / bank["root"] / take["file"])) as f:
        duration += f.getnframes() / f.getframerate()
print(json.dumps(dict(recordings=len(bank["takes"]), duration_s=duration)))
'''
MISSING = '''import json
from pathlib import Path
p = Path("examples")
m = json.loads((p / "modkit.json").read_text())
for name in m["files"]:
    if not (p / m["mod"] / name).is_file():
        print(json.dumps(dict(code="file.missing", file=name)))
        raise SystemExit(1)
'''
BROKEN = '''import json, struct
from pathlib import Path
p = Path("examples")
m = json.loads((p / "modkit.json").read_text())
for name in m["files"]:
    if name.endswith(".glb"):
        data = (p / m["mod"] / name).read_bytes()
        if data[:12] != struct.pack("<4sII", b"glTF", 2, len(data)):
            print(json.dumps(dict(file=m["mod"] + "/" + name, code="glb.invalid")))
            raise SystemExit(1)
'''
TASKS = [
    ("geometry", SCRIPT, "asset inspect static.glb",
     dict(nodes=3, materials=3, primitives=3, vertices=72, triangles=36)),
    ("copies", BUDGET, "optimize audit static.glb --copies 10",
     dict(mesh_nodes=3, unique_meshes=3, total=360)),
    ("recordings", VOICE, "voice check voice.json", dict(recordings=2, duration_s=0.4)),
    ("missing", MISSING, "project validate", dict(file="table.glb", code="file.missing")),
    ("truncated", BROKEN, "project validate",
     dict(file="mods/lab_unit/table.glb", code="glb.invalid")),
]


def measure(folder, name, script, command, expected):
    work = folder / name
    work.mkdir()
    target = work / "examples"
    shutil.copytree(ROOT / "examples", target, ignore=shutil.ignore_patterns(
        ".modkit", "__pycache__", "table.glb" if name == "missing" else ".git"))
    asset = target / "mods/lab_unit/table.glb"
    if name == "truncated":
        asset.write_bytes(asset.read_bytes()[:64])
    (work / "check.py").write_text(script, encoding="utf-8")
    commands = {"without": ["check.py"], "with": ["-m", "modkit", *command.split(),
                "--root", "examples", "--brief", "--no-measure"]}
    rows = {}
    for pair in range(6):
        for label in list(commands)[::1 if pair % 2 == 0 else -1]:
            args = commands[label]

            env = dict(os.environ, PYTHONPATH=str(ROOT) if label == "with" else "")
            run_dir = work / f"{pair}-{label}"
            run_dir.mkdir()
            shutil.copytree(target, run_dir / "examples")
            shutil.copyfile(work / "check.py", run_dir / "check.py")
            start = time.perf_counter()
            result = subprocess.run([sys.executable, "-B", *args], cwd=run_dir, env=env,
                                    capture_output=True, text=True, timeout=30)
            ms = round(1000 * (time.perf_counter() - start), 2)
            raw = result.stdout.strip()
            if result.returncode != int("code" in expected) or result.stderr.strip():
                raise RuntimeError((name, result.returncode, result.stderr, raw))
            obj = json.loads(raw)
            got = obj["issues"][0] if "issues" in obj else obj.get("metrics", obj)
            if name == "truncated":
                # Brief output can mark the longer absolute path with a trailing ellipsis.
                got["file"] = got["file"].removesuffix("...")
            if any(got.get(k) != v for k, v in expected.items()):
                raise ValueError((name, got, expected))
            row = rows.setdefault(label, dict(ms=[], command="python -B " + " ".join(args), stdout=raw))
            if row["stdout"] != raw:
                raise ValueError((name, raw))
            row["ms"].append(ms)
    return dict(answer=expected, runs=rows)


def main():
    report = {}
    traces = []
    with tempfile.TemporaryDirectory() as work:
        for name, script, command, expected in TASKS:
            result = measure(Path(work), name, script, command, expected)
            report[name] = result
            for label, row in result["runs"].items():
                row["median_ms"] = round(statistics.median(row["ms"]), 2)
                run = row["command"] + "\n" + row["stdout"]
                traces.extend([(script if label == "without" else "") + run, run])
    path = os.getenv("MODKIT_TOKENIZER_MODULE", str(Path(sys.prefix)/"bench/node_modules/js-tiktoken"))
    js = """const e=require(process.argv[1]).getEncoding("o200k_base");
    console.log(JSON.stringify(JSON.parse(require("fs").readFileSync(0,"utf8")).map(x=>e.encode(x,[],[]).length)));"""
    tokens = iter(json.loads(subprocess.check_output(["node", "-e", js, path],
                             input=json.dumps(traces), text=True)))
    for task in report.values():
        for row in task["runs"].values():
            row.update(first_tokens=next(tokens), repeat_tokens=next(tokens))
    print(json.dumps(dict(python=sys.version.split()[0], platform=sys.platform,
                          encoding="o200k_base", tasks=report), indent=2))


if __name__ == "__main__":
    main()

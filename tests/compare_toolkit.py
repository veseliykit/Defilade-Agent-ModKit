"""Matched local task, safe to run from an unpacked source tree."""
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = """import json, struct
from pathlib import Path
raw = Path("examples/static.glb").read_bytes()
size = struct.unpack_from("<I", raw, 12)[0]
g = json.loads(raw[20:20+size])
parts = [p for m in g["meshes"] for p in m["primitives"]]
def count(i):
    return g["accessors"][i]["count"]
assert all(p.get("mode", 4) == 4 for p in parts)
v = sum(count(p["attributes"]["POSITION"]) for p in parts)
t = sum(count(p["indices"]) // 3 for p in parts)
print(json.dumps(dict(vertices=v, triangles=t, primitives=len(parts),
                      materials=len(g["materials"]), nodes=len(g["nodes"]))))
"""
COMMANDS = {"without": ["inspect_fixture.py"],
            "with": ["-m", "modkit", "asset", "inspect", "static.glb",
                     "--root", "examples", "--brief", "--no-measure"]}

def main():
    report = {}
    traces = []
    calls = []
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)
        (folder / "examples").mkdir()
        shutil.copyfile(ROOT / "examples/static.glb", folder / "examples/static.glb")
        (folder / "inspect_fixture.py").write_text(SCRIPT, encoding="utf-8")
        env = dict(os.environ, PYTHONPATH=str(ROOT))
        for i in range(6):
            for name in (["without", "with"] if i%2 == 0 else ["with", "without"]):
                start = time.perf_counter()
                raw = subprocess.check_output([sys.executable, "-B", *COMMANDS[name]],
                                              cwd=folder, env=env, text=True)
                elapsed = round(1000 * (time.perf_counter() - start), 2)
                parsed = json.loads(raw)
                row = report.setdefault(name, dict(ms=[], stdout=raw.strip()))
                assert raw.strip() == row["stdout"]
                row["ms"].append(elapsed)
                answer = parsed.get("metrics", parsed)
                calls.append({k:answer[k] for k in ("nodes","materials","triangles","vertices","primitives")})
    assert all(r == calls[0] for r in calls)
    for name,row in report.items():
        row["median_ms"] = round(statistics.median(row["ms"]), 2)
        row["command"] = "python -B " + " ".join(COMMANDS[name])
        rerun = row["command"]+"\n"+row["stdout"]
        traces += [(SCRIPT if name=="without" else "")+rerun, rerun]
    path = os.getenv("MODKIT_TOKENIZER_MODULE", str(Path(sys.prefix)/"bench/node_modules/js-tiktoken"))
    js = """const e=require(process.argv[1]).getEncoding("o200k_base");
    console.log(JSON.stringify(JSON.parse(require("fs").readFileSync(0,"utf8")).map(x=>e.encode(x,[],[]).length)));"""
    tokens = json.loads(subprocess.check_output(["node","-e",js,path],input=json.dumps(traces),text=True))
    for i,row in enumerate(report.values()):
        row["first_tokens"],row["repeat_tokens"]=tokens[2*i:2*i+2]
    result = dict(encoding="o200k_base",python=sys.version.split()[0],answer=calls[0],runs=report)
    print(json.dumps(result, indent=2))
if __name__ == "__main__":
    main()
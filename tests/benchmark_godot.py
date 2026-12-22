"""Paired retail trials, using a local indexed workspace and a private game pack."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter
from uuid import uuid4

from benchmark_blender import HERE, snapshot


def run(root, assets, trials):
    source = Path(json.loads((root/".modkit/intel.json").read_bytes())["source"])
    if root.is_relative_to(source) or not all(a.startswith("@/") for a in assets):
        raise ValueError("use a separate existing index and @/ entries")
    before = snapshot(source)
    env = dict(os.environ, MODKIT_TOKEN_MODE="auto")
    pairs = []
    messages = set()
    reference = None

    def call(args):
        start = perf_counter()
        p = subprocess.run([sys.executable,"-B","-m","modkit","--root",root,*args],
                           cwd=HERE,capture_output=True,env=env,timeout=300)
        ms = 1000*(perf_counter()-start)
        data = json.loads(p.stdout)
        if (p.returncode or p.stderr or data["status"] not in ("passed","warning")
                or any(i["code"]!="godot.shutdown" for i in data["issues"])):
            raise RuntimeError(data["code"])
        return data,ms,len(p.stdout)

    with tempfile.TemporaryDirectory(dir=root/".modkit") as scratch:
        plan = Path(scratch)/"batch.json"
        plan.write_text(json.dumps({"jobs":[{"source":f} for f in assets]}),encoding="utf-8")
        for t in range(trials):
            pair = {}
            order = ["individual","batch"] if t%2==0 else ["batch","individual"]
            for mode in order:
                label = "godot-bench-"+uuid4().hex[:12]
                commands = [["validate",a] for a in assets] if mode=="individual" else [["batch",plan]]
                elapsed, size, rows = 0,0,[]
                for cmd in commands:
                    result, ms, length = call(["godot",*cmd,"--task",label,"--report","--measure-tokens"])
                    messages.update(i["observed"] for i in result["issues"])
                    if result["metrics"]["pack_copied"]:
                        raise RuntimeError("run godot doctor first to warm the private pack")
                    report = json.loads(Path(result["report"]).read_bytes())
                    for row in report["details"]["jobs"]:
                        rows.append({k:v for k,v in row.items() if k not in ("index","ms")})
                    elapsed += ms
                    size += length
                    print(t+1,mode,len(rows),round(ms),file=sys.stderr,flush=True)
                m = call(["metrics","--task",label])[0]["metrics"]
                if not (m["calls"]==m["game_runs"]==m["tokenized_calls"]==len(commands)
                        and m["stdout_bytes"]==size and len(rows)==len(assets)):
                    raise RuntimeError("incomplete measurements")
                if reference is None:
                    reference = rows
                if rows!=reference:
                    raise RuntimeError("per-asset evidence changed")
                pair[mode] = dict(wall_ms=round(elapsed,2),**{k:m[k] for k in (
                    "game_runs","game_ms","stdout_bytes","stdout_o200k_base","tokenization_ms","godot_samples")})
            pairs.append(pair)
    after = snapshot(source)
    if before!=after:
        raise RuntimeError("source tree changed during benchmark")
    medians = {mode:{k:round(median(p[mode][k] for p in pairs),3) for k in pairs[0][mode]}
               for mode in ("individual","batch")}
    savings = {k:round(100*(1-medians["batch"][k]/medians["individual"][k]),2)
               for k in ("wall_ms","stdout_bytes","stdout_o200k_base")}
    return dict(models=len(assets),source_files=len(before),source_bytes=sum(s[0] for s in before.values()),
                source_unchanged=True,per_asset_evidence_equal=True,alternating_trials=pairs,
                medians=medians,saved_percent=savings,game=result["metrics"]["game"],
                engine=result["metrics"]["engine"],shutdown_messages=sorted(messages),codex_tokens=None)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--trials",type=int,choices=range(1,11),default=2)
    parser.add_argument("assets",nargs="+")
    args = parser.parse_args()
    print(json.dumps(run(args.root.resolve(),args.assets,args.trials),indent=2))

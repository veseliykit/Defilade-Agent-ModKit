"""Measure equivalent lookups in an existing private engine snapshot. No game launch."""
import argparse
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
import time
from uuid import uuid4

HERE = Path(__file__).resolve().parents[1]


def query(root,*tokens):
    start = time.perf_counter()
    p = subprocess.run([sys.executable,"-B","-m","modkit","--root",root,*tokens],
                       cwd=HERE,capture_output=True,timeout=60)
    wall = (time.perf_counter()-start)*1000
    data = json.loads(p.stdout)
    if p.returncode or p.stderr or data["status"]!="passed":
        raise RuntimeError(data["code"])
    return data["metrics"],wall,len(p.stdout)


def measure(root,keys):
    if not 2<=len(keys)<=8:
        raise ValueError("provide two to eight unique unambiguous identifiers")
    rows = []
    first = None
    for order in (["single","group"],["group","single"]):
        trial = {}
        for mode in order:
            label = "api-"+uuid4().hex[:12]
            items = []
            duration = size = 0
            jobs = [[k] for k in keys] if mode=="single" else [keys]
            for job in jobs:
                data,ms,n = query(root,"engine","inspect",*job,"--measure-tokens","--task",label)
                if data["total"]!=len(job) or data["next_offset"] is not None:
                    raise RuntimeError("ambiguous or missing declaration")
                items.extend(data["matches"])
                duration += ms
                size += n
            if first is None:
                first = items
            if items!=first or len({i["id"] for i in items})!=len(keys):
                raise RuntimeError("unequal response contents")
            stats = query(root,"metrics","--task",label)[0]
            if stats["tokenized_calls"]!=len(jobs) or size!=stats["stdout_bytes"]:
                raise RuntimeError("missing local metrics")
            trial[mode] = dict(wall_ms=round(duration,2),stdout_bytes=size,calls=len(jobs),
                               stdout_o200k_base=stats["stdout_o200k_base"])
        rows.append(trial)
    medians = {mode:{k:round(median(r[mode][k] for r in rows),3) for k in rows[0][mode]}
               for mode in ("single","group")}
    saved = {k:round(100*(1-medians["group"][k]/medians["single"][k]),2)
             for k in ("wall_ms","stdout_o200k_base")}
    return dict(game=data["game"],identifiers=len(keys),trials=rows,medians=medians,
                savings_percent=saved,equivalent=True,codex_tokens=None)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("keys",nargs="+")
    args = parser.parse_args()
    print(json.dumps(measure(args.root.resolve(),args.keys),indent=2))

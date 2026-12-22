"""Read-only production benchmark. Keep all inputs, logs and images outside the bundle."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
from modkit.asset import asset


def snapshot(path):
    def item(f):
        h = hashlib.sha256()
        with f.open("rb") as stream:
            for chunk in iter(lambda:stream.read(1<<20),b""):
                h.update(chunk)
        st = f.stat()
        return (st.st_size,st.st_mtime_ns,h.hexdigest())
    return {f.relative_to(path):item(f) for f in path.rglob("*") if f.is_file()}


def run(src,work,trials):
    env = dict(os.environ,MODKIT_TOKEN_MODE="auto",MODKIT_TASK="benchmark-v03")
    before = snapshot(src)
    models = sorted(src/n for n in before if n.suffix.lower()==".glb")
    assert models and len(models)<=64
    expected = [asset(f,{},check=False)["metrics"]["triangles"] for f in models]
    (work/"inspect.json").write_text(json.dumps({"jobs":[{"source":str(f)} for f in models]}))

    def cmd(*args):
        t = perf_counter()
        proc = subprocess.run([sys.executable,"-B","-m","modkit","--root",work,*args],
                              cwd=HERE,capture_output=True,env=env,timeout=600)
        ms = (perf_counter()-t)*1000
        data = json.loads(proc.stdout)
        if proc.returncode or proc.stderr:
            raise RuntimeError(data["code"])
        return data,ms,len(proc.stdout)

    def verify(rows):
        assert [r["metrics"]["triangles"] for r in rows]==expected
        return [{k:r["metrics"][k] for k in ("objects","meshes","dimensions","interval","mesh_names",
                "triangles","blender")} for r in rows]

    stats = {k:[] for k in ("individual","batch","cached")}
    for trial in range(trials):
        outputs = {}
        order = ["individual","batch"] if trial%2==0 else ["batch","individual"]
        for label in order+["cached"]:
            if label=="individual":
                sequence = [cmd("blender","inspect",str(f),"--fresh") for f in models]
                rows = [r for r,_,_ in sequence]
            else:
                flags = ["--fresh"] if label=="batch" else []
                sequence = [cmd("blender","batch","inspect.json","--report",*flags)]
                data = sequence[0][0]
                rows = json.loads(Path(data["report"]).read_bytes())["details"]["jobs"]
                assert data["metrics"]["reused"]==(len(models) if label=="cached" else 0)
            outputs[label] = verify(rows)
            m = cmd("metrics","--last",str(len(sequence)))[0]["metrics"]
            assert m["calls"]==len(sequence) and m["stdout_bytes"]==sum(s for _,_,s in sequence)
            assert m["blender_runs"]=={"individual":len(models),"batch":1,"cached":0}[label]
            stats[label].append(dict(wall_ms=round(sum(ms for _,ms,_ in sequence),3),
                                     commands=len(sequence),launches=m["blender_runs"],
                                     stdout_bytes=m["stdout_bytes"],o200k_base=m["stdout_o200k_base"],
                                     tokenization_ms=m["tokenization_ms"]))
            print(trial+1,label,stats[label][-1]["wall_ms"],flush=True)
        assert outputs["individual"]==outputs["batch"]==outputs["cached"]
    assert before==snapshot(src)
    medians = {k:median(d["wall_ms"] for d in v) for k,v in stats.items()}
    gains = {k:round((1-medians[k]/medians["individual"])*100,2) for k in ("batch","cached")}
    data = dict(models=len(models),triangles=sum(expected),source_files=len(before),
                verified_unchanged=True,matched_measurements=True,blender=rows[0]["metrics"]["blender"],
                trials=stats,median_ms=medians,time_reduction_pct=gains,
                totals=cmd("metrics")[0]["metrics"])
    (HERE/"results/blender-0.3.json").write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
    print(medians,gains,flush=True)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--trials",type=int,default=3)
    args = p.parse_args()
    src = args.source.resolve(strict=True)
    if not __debug__ or not src.is_dir() or HERE.is_relative_to(src) or args.trials<1:
        raise ValueError("use an external directory, a positive trial count and Python assertions")
    (HERE/".runtime").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=HERE/".runtime") as tmp:
        run(src,Path(tmp),args.trials)

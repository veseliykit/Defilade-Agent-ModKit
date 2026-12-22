"""Opt-in paired CLI benchmark on a read-only release and two local logs."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import platform
from statistics import median
import subprocess
import sys
import tempfile
import time
import zipfile

HERE = Path(__file__).resolve().parents[1]
PYTHON = [sys.executable,"-B"]
CURRENT = [*PYTHON,"-m","modkit"]
READ = [*PYTHON,"-c",
        "import pathlib,sys;sys.stdout.buffer.write(b''.join(pathlib.Path(f).read_bytes() for f in sys.argv[1:]))"]
PREVIOUS = [*PYTHON,"-c",
            "import runpy,sys;sys.path.insert(0,sys.argv.pop(1));runpy.run_module('modkit',run_name='__main__')"]
ENCODE = """const enc = require('./.runtime/bench/node_modules/js-tiktoken').getEncoding('o200k_base');
const data = JSON.parse(require('fs').readFileSync(0,'utf8'));
console.log(JSON.stringify(data.map(x => enc.encode(x,[],[]).length)));"""


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1<<20),b""):
            h.update(chunk)
    s = path.stat()
    return s.st_size,s.st_mtime_ns,h.hexdigest()


def snapshot(path):
    return {f.relative_to(path):digest(f) for f in sorted(path.rglob("*")) if f.is_file()}


def run(cmd):
    t = time.perf_counter()
    proc = subprocess.run(cmd,cwd=HERE,capture_output=True,timeout=240)
    ms = (time.perf_counter()-t)*1000
    if proc.returncode or proc.stderr:
        raise RuntimeError(f"Child failed ({proc.returncode}), inspect locally. "+str(proc.stdout[:250]))
    return ms,proc.stdout.decode("utf8")


def compare(before,after):
    return round(100*(1-after/before),2)


def main(args,work):
    src = args.source.resolve(strict=True)
    file = (src/args.script).resolve(strict=True)
    assert file.is_relative_to(src) and not work.resolve().is_relative_to(src)
    assert not HERE.is_relative_to(src)
    logs = [args.log.resolve(strict=True),args.baseline.resolve(strict=True)]
    assert len(set(logs))==2
    legacy = work/"legacy"
    with zipfile.ZipFile(args.old_wheel) as z:
        z.extractall(legacy)
    old = [*PREVIOUS,str(legacy)]
    kit = [*CURRENT,"--root",str(work)]
    assert json.loads(run(old+["doctor","--root",str(work)])[1])["metrics"]["version"]=="0.1.0"
    env = json.loads(run(kit+["doctor"])[1])["metrics"]
    assert env["version"]=="0.2.0" and env["khronos"]
    before, log_hash = snapshot(src), [digest(p) for p in logs]
    models = sorted(f for f in before if f.suffix.lower()==".glb")
    assert models and not (src/"modkit.json").exists(), "expected an unconfigured release"
    trials, samples = defaultdict(list), {}
    run(kit+["metrics","enable"])

    def invoke(label,cmd,raw=False):
        ms, text = run(cmd)
        trials[label].append(round(ms,3))
        samples[label] = text
        return text if raw else json.loads(text)

    def verify_checks():
        db = json.loads((work/".modkit/intel.json").read_bytes())
        assert len(db["checks"])==len(models)
        return {key:(value["status"],value["issues"],value["metrics"]) for key,value in db["checks"].items()}

    def previous():
        elapsed, responses, checks = 0, [], {}
        for model in models:
            ms, raw = run(old+["asset","validate",str(src/model),"--root",str(work)])
            r = json.loads(raw)
            assert r["count"]==len(r["issues"]) and r["metrics"]["khronos"] in ("passed","warning")
            for issue in r["issues"]:
                issue["file"] = model.as_posix()
            checks[model.as_posix()] = (r["status"],r["issues"],r["metrics"])
            elapsed += ms
            responses.append(raw)
        trials["old_individual"].append(round(elapsed,3))
        samples["old_individual"] = "".join(responses)
        return checks

    cold = invoke("initial",kit+["index","--source",str(src),"--validate-assets"])
    assert cold["metrics"]["processed"]==len(models)
    reference = verify_checks()
    issues = [i for _,rows,_ in reference.values() for i in rows]
    print("Validated initial snapshot",flush=True)
    for i in range(args.trials):
        # Alternate old and new batch order. Predecessor has no release manifest to cache against.
        if i%2==0:
            assert previous()==reference
        for label,flags in (("full",["--full"]),("cached",[]),("cached_stat",["--trust-stat"])):
            result = invoke(label,kit+["index","--validate-assets",*flags])
            assert result["count"]==len(issues) and verify_checks()==reference
            counts = result["metrics"]
            assert counts["processed"]==(len(models) if flags==["--full"] else 0)
            assert counts["reused"]+counts["processed"]==len(models)
        if i%2:
            assert previous()==reference
        invoke("index_full",kit+["index","--full"])
        invoke("index_cached",kit+["index"])
        plain = invoke("script_read",READ+[str(file)],True)
        excerpt = "\n".join(plain.splitlines()[args.start-1:args.end])
        part = invoke("function",kit+["context","function",args.script,args.symbol])["metrics"]
        assert part["text"]==excerpt and not part["more"] and (part["start"],part["end"])==(args.start,args.end)
        invoke("logs_read",READ+list(map(str,logs)),True)
        diag = invoke("diagnose",kit+["diagnose",str(logs[0]),"--baseline",str(logs[1])])
        print("Verified paired trial",i+1,flush=True)
    stats = json.loads(run(kit+["metrics","--report"])[1])["metrics"]
    assert stats["calls"]==1+7*args.trials and stats["invalid_records"]==0
    assert stats["stdout_bytes"]==sum(len(samples[key].encode()) for key in ["initial"])+sum(
        len(samples[key].encode())*args.trials for key in ("full","cached","cached_stat","index_full",
                                                          "index_cached","function","diagnose"))
    samples["excerpt_only"] = excerpt
    samples["warnings_only"] = "".join(line for line in samples["logs_read"].splitlines(True)
                                       if line.lstrip().startswith(("ERROR:","WARNING:","SCRIPT ERROR:")))
    assert before==snapshot(src) and log_hash==[digest(p) for p in logs], "source changed during measurement"
    tokens = json.loads(subprocess.run(["node","-e",ENCODE],cwd=HERE,input=json.dumps(list(samples.values())).encode(),
                        capture_output=True,check=True,timeout=120).stdout)
    volume = {k:dict(bytes=len(s.encode()),o200k_base=t) for (k,s),t in zip(samples.items(),tokens)}
    med = {k:round(median(v),3) for k,v in trials.items()}
    data = dict(trials=args.trials,platform=platform.system(),python=platform.python_version(),
                validator=env["khronos"],source_files=len(before),source_bytes=sum(s[0] for s in before.values()),
                scripts=sum(p.suffix==".gd" for p in before),source_unchanged=True,logs_unchanged=True,
                initial=cold["metrics"],model_states=dict(Counter(v[0] for v in reference.values())),
                warnings=sum(v["measurements"].get("warnings",0) for v in issues),
                same_per_model_results=True,excerpt_matches=True,diagnosis=diag["metrics"],
                wall_ms=dict(trials),median_ms=med,volume=volume,metrics=stats,
                time_reduction_pct={a+"_to_"+b:compare(med[a],med[b]) for a,b in (
                    ("old_individual","full"),("old_individual","cached"),("full","cached"),
                    ("full","cached_stat"),("index_full","index_cached"))},
                context_reduction_pct={a+"_to_"+b:compare(volume[a]["o200k_base"],volume[b]["o200k_base"])
                     for a,b in (("script_read","function"),("logs_read","diagnose"),("old_individual","cached"))})
    (HERE/"results/production-0.2.json").write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:data[k] for k in ("median_ms","volume","time_reduction_pct","context_reduction_pct")}))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    p = argparse.ArgumentParser()
    for field in ("source","log","baseline","old-wheel"):
        p.add_argument("--"+field,type=Path,required=True)
    for field in ("script","symbol","start","end"):
        p.add_argument("--"+field,type=int if field in ("start","end") else str,required=True)
    p.add_argument("--trials",type=int,default=5)
    opts = p.parse_args()
    assert opts.trials>=1 and not HERE.is_relative_to(opts.source.resolve())
    (HERE/".runtime").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=HERE/".runtime") as tmp:
        main(opts,Path(tmp))

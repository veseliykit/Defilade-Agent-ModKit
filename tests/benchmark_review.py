"""Compare an existing passing review to its standalone commands. No game launch."""
import argparse
from pathlib import Path
import json
import statistics
import subprocess
import sys
import time
import uuid

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(KIT))
from modkit.review import plan,check_input
from modkit.core import read
from modkit.metrics import task_id


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=KIT/"examples")
    parser.add_argument("--file",default="review.json")
    parser.add_argument("--pairs",type=int,default=4)
    args=parser.parse_args()
    root=args.root.resolve()
    manifest=check_input(root,args.file)
    jobs=plan(root,read(manifest))
    if not 2<=args.pairs<=20:parser.error("need 2 to 20 pairs")
    task="review-bench-"+uuid.uuid4().hex
    journal=root/".modkit/metrics.jsonl"
    log_start=journal.stat().st_size if journal.exists() else 0
    batch=["review","run",args.file]
    single=[list(cmd) for cmd,_ in jobs.values()]

    def run(group,measured):
        rows=[]
        start=time.perf_counter()
        for cmd in group:
            program=[sys.executable,"-B","-m","modkit",*cmd,"--root",str(root),"--task",task,
                     "--measure-tokens" if measured else "--no-measure"]
            raw=subprocess.check_output(program,cwd=KIT)
            rows.append(json.loads(raw))
        return round((time.perf_counter()-start)*1000,2),rows

    run(single,False)
    run([batch],False)
    results={}
    order=[]
    for measured in (True,False):
        label="with_metrics" if measured else "without_metrics"
        trials={"individual":[],"review":[]}
        for i in range(args.pairs):
            response={}
            for key in (["individual","review"] if i%2==0 else ["review","individual"]):
                ms,rows=run(single if key=="individual" else [batch],measured)
                trials[key].append(ms)
                if measured:order.append((key,len(rows)))
                response[key]=rows
            saved=read(root/".modkit/reports/review-run.json")["details"]["checks"]
            if response["review"][0]["metrics"]["passed"]!=len(jobs):
                raise RuntimeError("expected all checks to pass")
            for key,individual in zip(jobs,response["individual"]):
                if individual["metrics"]!=saved[key]["metrics"] or individual["issues"]!=saved[key]["issues"]:
                    raise RuntimeError("different results for "+key)
        results[label]=trials
    with journal.open("rb") as f:
        f.seek(log_start)
        entries=[json.loads(line) for line in f]
    entries=[r for r in entries if r["task"]==task_id(task)]
    if len(entries)!=sum(n for _,n in order):raise RuntimeError("missing metrics")
    for field in ("stdout_o200k_base","stdout_bytes"):
        index=0
        totals={"individual":[],"review":[]}
        for key,n in order:
            totals[key].append(sum(row[field] for row in entries[index:index+n]))
            index+=n
        results[field]=totals
    for group in results.values():
        a,b=[statistics.median(v) for v in group.values()]
        group.update(medians=[round(a,2),round(b,2)],reduction_pct=round(100*(1-b/a),1))
    print(json.dumps(dict(jobs=len(jobs),pairs_per_mode=args.pairs,matched=True,results=results),indent=2))


if __name__=="__main__":
    main()

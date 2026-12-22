"""Measure persistent check reuse on one unchanged animation, including process startup."""
from pathlib import Path
from statistics import median
import tempfile
import shutil
import subprocess
import json
import sys
import time

KIT=Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory() as work:
        root=Path(work)/"sample"
        shutil.copytree(KIT/"examples",root,ignore=shutil.ignore_patterns(".modkit"))
        jobs=json.loads((root/"impact-review.json").read_text(encoding="utf-8"))["checks"]
        (root/"repeat.json").write_text(json.dumps({"checks":{"animation":jobs["animation"]}}),encoding="utf8")
        def measure(force):
            cmd=[sys.executable,"-B","-m","modkit","review","run","repeat.json","--brief",
                 "--root",str(root),"--measure-tokens","--task","sample-motion"]
            if force:
                cmd.append("--fresh")
            start=time.perf_counter()
            reply=json.loads(subprocess.check_output(cmd,cwd=KIT))
            ms=round((time.perf_counter()-start)*1000,1)
            assert reply["status"]=="passed" and reply["metrics"]["cached"]==int(not force)
            row=json.loads((root/".modkit/metrics.jsonl").read_text(encoding="utf8").splitlines()[-1])
            report=json.loads((root/".modkit/reports/review-run.json").read_text(encoding="utf8"))
            assert row["blender_runs"]==int(force)
            return ms,report["details"]["checks"]["animation"]
        _,reference=measure(True)
        groups={"fresh_ms":[],"cached_ms":[]}
        for i in range(4):
            for force in ([True,False] if not i%2 else [False,True]):
                ms,response=measure(force)
                assert response["metrics"]==reference["metrics"] and response["issues"]==reference["issues"]
                groups["fresh_ms" if force else "cached_ms"].append(ms)
        a,b=[median(v) for v in groups.values()]
        print(json.dumps(dict(**groups,medians=[round(a,2),round(b,2)],reduction_pct=round(100*(1-b/a),1),
                              launches=[4,0],matched=True),indent=2))


if __name__=="__main__":
    main()

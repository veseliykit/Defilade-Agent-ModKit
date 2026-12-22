"""Repeat real CLI calls on an isolated sample. No source path or raw audio in results."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"


def run(root, *args, expect=0):
    t = perf_counter()
    p = subprocess.run([sys.executable, "-B", "-m", "modkit", *args, "--root", str(root), "--json"],
                       cwd=ROOT, capture_output=True, timeout=180)
    elapsed = round((perf_counter() - t) * 1000, 2)
    obj = json.loads(p.stdout)
    if p.returncode != expect or obj["exit"] != expect or p.stderr:
        raise RuntimeError(p.stdout[:500])
    metrics = {k:v for k,v in obj["metrics"].items() if k not in ("output","archive")}
    return dict(command=" ".join(args), milliseconds=elapsed, stdout_bytes=len(p.stdout), metrics=metrics,
                status=obj["status"], code=obj["code"], exit=p.returncode)


def main():
    results = []
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)/"input"
        shutil.copytree(ROOT/"examples",root,ignore=shutil.ignore_patterns(".modkit"))
        for _ in range(2):
            rows = []
            rows.append(run(root,"asset","prepare","static.glb","--profile","bake.json"))
            rows.append(run(root,"animation","validate","contact.glb","--profile","rotor",expect=1))
            rows.append(run(root,"voice","build","voice.json"))
            bank = root/".modkit/voice/banks/tones.ogg"
            pcm = subprocess.check_output([os.getenv("MODKIT_FFMPEG","ffmpeg"),"-v","error","-i",
                                           str(bank),"-f","s16le","-"])
            rows[-1]["decoded_sha256"] = hashlib.sha256(pcm).hexdigest()
            rows.append(run(root,"build"))
            rows.append(run(root,"project","validate","--changed-only"))
            results.append(rows)
    for a,b in zip(*results):
        a_stats,b_stats = a["metrics"].copy(),b["metrics"].copy()
        for stats in (a_stats,b_stats):
            stats.pop("changed",None)
            stats.pop("affected",None)
            if a["command"].startswith("asset "):
                stats.pop("sha256",None)
        if (a_stats,a.get("decoded_sha256"),a["code"]) != (b_stats,b.get("decoded_sha256"),b["code"]):
            raise RuntimeError("results differed for " + a["command"])
    OUT.mkdir(exist_ok=True)
    (OUT/"measurements.json").write_text(json.dumps(results,indent=2)+"\n", encoding="utf-8")
    print(json.dumps([[r["command"],r["milliseconds"],r["stdout_bytes"],r["code"]]
                      for rows in results for r in rows]))


if __name__ == "__main__":
    main()

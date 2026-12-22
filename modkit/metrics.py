"""Local command measurements. Never persist argv, output text or input paths."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
from statistics import median
import sys
import time

from .core import compact, inside, issue, need, read, result, save, tool

CONFIG = ".modkit/measurement.json"
EVENTS = ".modkit/metrics.jsonl"

# Each CLI process serves one invocation. Count child launches, including nested validation.
_blender_runs = 0


def blender_started():
    global _blender_runs
    _blender_runs += 1


def launches():
    return _blender_runs


def enabled(root):
    path = inside(root, CONFIG)
    return not path.is_file() or read(path).get("enabled") is True


def tokenizer():
    module = os.getenv("MODKIT_TOKENIZER_MODULE")
    if not module:
        module = Path(sys.prefix)/"bench/node_modules/js-tiktoken"
    directory = Path(module)
    need(tool("node") and directory.is_absolute() and directory.is_dir(),
         "install js-tiktoken locally and set MODKIT_TOKENIZER_MODULE to its absolute folder")
    return str(directory)


def count_tokens(module,line):
    program = """const enc = require(process.argv[1]).getEncoding("o200k_base");
    console.log(enc.encode(require("fs").readFileSync(0,"utf8"),[],[]).length);"""
    proc = subprocess.run([tool("node"),"-e",program,module],input=line.encode(),
                          capture_output=True,timeout=30,cwd=Path(__file__).parent,check=True)
    return int(proc.stdout)


def task_id(label):
    return hashlib.sha256(label.encode()).hexdigest()[:20] if label else None


def recorder(root, args, argv, start):
    if args.dry_run or args.no_measure or args.family == "metrics" or not (args.measure or enabled(root)):
        return None
    module = None
    if args.measure_tokens:
        module = tokenizer()
    elif os.getenv("MODKIT_TOKEN_MODE","auto")!="bytes":
        try:
            module = tokenizer()
        except ValueError:
            pass  # The offline tokenizer is optional.
    target = inside(root, EVENTS)
    # Omit presentation options. Equal requests can still refer to changed files.
    tokens = [x for x in argv if x not in ("--json","--measure","--measure-tokens","--report")]
    signature = hashlib.sha256(compact(tokens).encode()).hexdigest()[:24]
    initial_runs = launches()
    input_size = len(" ".join(argv).encode())
    def record(payload, line):
        m = payload["metrics"]
        name = payload["command"]
        event = dict(at=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                     command=name, request=signature, task=task_id(args.task), status=payload["status"],
                     blender_runs=launches()-initial_runs, views=m.get("rendered_views",0),
                     game_runs=m.get("game_runs",0), game_ms=m.get("game_ms",0),
                     godot_samples=m.get("samples",0) if name.startswith(("godot ","profile ","runtime ","benchmark ","optimize ")) else 0,
                     cached_work_ms=m.get("cached_work_ms",0),
                     elapsed_ms=round((time.perf_counter()-start)*1000,3),
                     argv_bytes=input_size, stdout_bytes=len(line.encode()), issues=payload["count"],
                     checked=m.get("processed",int(name in ("asset validate","animation validate"))), cache_hits=m.get("reused",0),
                     index_hits=m.get("unchanged",m.get("hash_reuse",0)), hashed_bytes=m.get("bytes_hashed",0),
                     log_bytes=m.get("log_bytes",0), occurrences=m.get("occurrences",0),
                     groups=m.get("groups",0), errors=m.get("errors",0))
        for key in ("checked","cache_hits","index_hits","hashed_bytes","log_bytes",
                    "occurrences","groups","errors"):
            if type(event[key]) is not int:
                event[key] = 0
        if module:
            t = time.perf_counter()
            try:
                event["stdout_o200k_base"] = count_tokens(module,line)
            except (OSError,ValueError,subprocess.SubprocessError):
                print("Local token count unavailable. Bytes only.",file=sys.stderr)
            event["tokenization_ms"] = round((time.perf_counter()-t)*1000,3)
        try:
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open("ab") as stream:
                stream.write((compact(event)+"\n").encode())
        except OSError:
            print("Metrics unavailable. Check workspace write access.",file=sys.stderr)
    return record


def summary(rows):
    counter = Counter(r["status"] for r in rows)
    checks = [r["request"] for r in rows if r["command"].endswith((" validate"," check"))
              or r["command"] in ("index","diagnose","verify")]
    values = {k:sum(r[k] for r in rows) for k in ("argv_bytes","stdout_bytes","issues",
              "checked","cache_hits","index_hits","hashed_bytes","log_bytes","errors",
              "occurrences","groups")}
    values.update(blender_runs=sum(r.get("blender_runs",0) for r in rows),
                  game_runs=sum(r.get("game_runs",0) for r in rows),
                  game_ms=round(sum(r.get("game_ms",0) for r in rows),3),
                  godot_samples=sum(r.get("godot_samples",0) for r in rows),
                  rendered_views=sum(r.get("views",0) for r in rows),
                  cached_work_ms=round(sum(r.get("cached_work_ms",0) for r in rows),3))
    counted = [r["stdout_o200k_base"] for r in rows if "stdout_o200k_base" in r]
    return dict(calls=len(rows),tokenized_calls=len(counted),
                stdout_o200k_base=sum(counted) if counted else None,
                tokenization_ms=round(sum(r.get("tokenization_ms",0) for r in rows),3),
                total_ms=round(sum(r["elapsed_ms"] for r in rows),3),
                median_ms=round(median([r["elapsed_ms"] for r in rows]),3) if rows else None,
                statuses=dict(counter),repeated_checks=len(checks)-len(set(checks)),
                repeated_requests=len(rows)-len({r["request"] for r in rows}),**values)


def transcript(root, name):
    """Count explicitly supplied visible task events locally, without logging any text."""
    path = inside(root, name.replace("\\","/"))
    need(path.is_file() and path.stat().st_size <= 16*1024*1024, "expected a transcript up to 16 MiB")
    events = read(path)["events"]
    kinds = {"request","instructions","assistant","command","source","patch","tool","feedback","final"}
    need(isinstance(events,list) and 0<len(events)<=50000, "invalid event count")
    for event in events:
        need(isinstance(event,dict) and set(event)=={"kind","text"} and event["kind"] in kinds
             and isinstance(event["text"],str), "expected supported kind and text")
    module = tokenizer()
    js = """const enc = require(process.argv[1]).getEncoding("o200k_base");
    const rows = JSON.parse(require("fs").readFileSync(0, "utf8"));
    console.log(JSON.stringify(rows.map(x=>enc.encode(x,[],[]).length)));"""
    proc = subprocess.run([tool("node"),"-e",js,module],input=compact([e["text"] for e in events]).encode(),
                          capture_output=True,timeout=120,cwd=Path(__file__).parent,check=True)
    counts = json.loads(proc.stdout)
    need(len(counts)==len(events), "incomplete tokenizer output")
    sums = Counter()
    for e, value in zip(events,counts):
        sums[e["kind"]] += value
    return result(dict(events=len(events),visible_o200k_base=sum(counts),by_kind=dict(sums)),
                  details=dict(tokens=counts))


def metrics(root, args):
    if args.operation == "transcript":
        need(args.last is None and not args.command and not args.compare_previous,"filters require metrics show")
        return transcript(root,args.transcript)
    if args.operation != "show":
        need(args.last is None and not args.command and not args.compare_previous, "filters require metrics show")
        if not args.dry_run:
            save(inside(root,CONFIG),dict(enabled=args.operation=="enable"))
        return result(dict(enabled=enabled(root),requested=args.operation,dry_run=args.dry_run))
    need(args.last is None or args.last>0, "last must be positive")
    path = inside(root,EVENTS)
    rows = []
    bad = 0
    if path.is_file():
        with path.open("rb") as stream:
            for line in stream:
                try:
                    row = json.loads(line)
                    if args.task and row.get("task") != task_id(args.task):
                        continue
                    if args.command and row["command"] != args.command:
                        continue
                    summary([row])
                    rows.append(row)
                except (TypeError, ValueError, UnicodeError, KeyError):
                    bad += 1
    comparison = None
    if args.compare_previous:
        need(args.last and len(rows)>=2*args.last,"comparison needs two complete windows of --last N events")
        comparison = summary(rows[-2*args.last:-args.last])
    if args.last:
        rows = rows[-args.last:]
    groups = defaultdict(list)
    for row in rows:
        groups[row["command"]].append(row)
    data = summary(rows)
    if comparison:
        keys = ["total_ms","tokenization_ms","stdout_bytes","cache_hits","issues","repeated_checks","blender_runs","rendered_views",
                "game_runs","game_ms","godot_samples"]
        if comparison["tokenized_calls"]==data["tokenized_calls"]==args.last:
            keys.append("stdout_o200k_base")
        data["delta_vs_previous"] = {k:round(data[k]-comparison[k],3) for k in keys}
    data.update(enabled=enabled(root),task_filtered=bool(args.task),commands={k:len(v) for k,v in groups.items()},
                codex_tokens=None,invalid_records=bad)
    issues = [issue("metrics.invalid",observed=bad,status="warning")] if bad else []
    return result(data,issues,dict(previous=comparison,by_command={k:summary(v) for k,v in groups.items()},events=rows))

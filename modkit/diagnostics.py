"""Summarize local Godot and Blender logs without running either application."""
import hashlib
import re

from .core import compact, inside, issue, linked, need, read, result, save
from .intelligence import INDEX, load, locate

HEADER = re.compile(r"(?:^|\s)\[?(?:SCRIPT |USER |SHADER )?(ERROR|WARNING|FATAL)\]?\s*:?\s+(.+)",re.I)
TRACE = re.compile(r'File "([^"]+)", line (\d+)')
LOCATION = re.compile(r'((?:res://|user://)?[\w./\\-]+\.(?:gd|gdshader|py|cpp|cs|tscn)):(\d+)',re.I)
EXCEPTION = re.compile(r"^(?:[\w.]+(?:Error|Exception|Interrupt)|Exception|Error):\s*.*")
SIGNAL = re.compile(r"Godot Engine v|^Blender \d|Blender quit|^\s*Godot v",re.I)


def clean(text):
    text = re.sub(r"(?i)\b(?:authorization|token|key|password|secret|api[_-]?key)\b\s*[:=].*",
                  "[redacted]",text)
    text = re.sub(r"(?i)\b(?:bearer\s+\S+|sk-[\w-]{12,}|[\w.+-]+@[\w.-]+)\b","[redacted]",text)
    text = re.sub(r'(?i)(?:[a-z]:[\\/]|/(?:home|users|tmp)/)[^"\r\n]*',"<path>",text)
    text = re.sub(r"\b0x[0-9a-fA-F]+\b","<address>",text)
    return " ".join(text.split())[:220]


def resolve(db, file, line):
    path = file.replace("\\","/").removeprefix("res://")
    base = path.split("/")[-1]
    if db:
        if path not in db["files"]:
            exact = [n for n in db["files"] if path.endswith("/"+n)]
            if len(exact)==1:
                path = exact[0]
            elif "/" not in path or ":" in path or path.startswith("/"):
                path = base
        name, symbol = locate(db,path,line)
        if name:
            return dict(file=name,line=line,symbol=symbol,indexed=True)
    return dict(file=clean(base),line=line,symbol=None,indexed=False)


def extract(file, db):
    need(file.is_file() and not linked(file), "expected a regular log file")
    groups, stack, active = {}, [], None
    recognized = pending = False
    def commit():
        if not active:
            return
        frames = active.pop("frames")
        # Prefer an indexed frame. Blender tracebacks list the innermost frame last.
        if active.pop("python"):
            frames.reverse()
        frame = next((f for f in frames if f["indexed"]),None)
        if frame is None:
            frame = next((f for f in frames if f["file"].endswith((".gd",".py",".gdshader"))),
                         frames[0] if frames else None)
        active["source"] = frame
        key = [active["kind"],active["message"],(frame or {}).get("file"),(frame or {}).get("line")]
        fingerprint = hashlib.sha256(compact(key).encode()).hexdigest()[:20]
        if fingerprint not in groups:
            groups[fingerprint] = dict(active,count=0)
        groups[fingerprint]["count"] += 1

    with file.open(encoding="utf-8-sig",errors="replace") as stream:
        for i, raw in enumerate(stream,1):
            line = raw.strip()
            if "Traceback (most recent call last)" in line:
                commit()
                stack, active, pending = [], None, True
                continue
            frame = TRACE.search(line)
            if frame:
                stack.append(resolve(db,frame[1],int(frame[2])))
                continue
            header = HEADER.search(line)
            python = bool(EXCEPTION.match(line))
            if python or header:
                if python:
                    pending = False
                commit()
                kind = "warning" if not python and header[1].lower()=="warning" else "error"
                active = dict(kind=kind,message=clean(line if python else header[2]),
                              log_line=i,frames=stack if python else [],python=python)
                stack = []
            elif SIGNAL.search(line):
                recognized = True
            if active and (header or line.startswith(("at:","[","res://","->","in "))):
                for match in LOCATION.finditer(line):
                    active["frames"].append(resolve(db,match[1],int(match[2])))
    commit()
    need(not pending, "incomplete traceback, collect the end of the log")
    need(recognized or groups, "no recognizable Godot or Blender diagnostics")
    return groups


def diagnose(root,args):
    need(bool(args.log) != args.latest,"provide a log or --latest")
    if args.latest:
        folder = root/args.logs
        candidates = [p for p in folder.glob("*.log") if p.is_file() and not linked(p)]
        need(candidates,"no log files found")
        file = max(candidates,key=lambda f:(f.stat().st_mtime_ns,f.name))
    else:
        file = root/args.log
    db = load(root) if inside(root,INDEX).is_file() else None
    history = inside(root,".modkit/diagnostics/"+hashlib.sha256(str(file.resolve()).encode()).hexdigest()+".json")
    baseline = root/args.baseline if args.baseline else None
    try:
        current = extract(file,db)
        previous = None
        if baseline:
            previous = {k:g["count"] for k,g in extract(baseline,db).items()}
        elif args.previous:
            need(history.exists(),"no previous run for this log path")
            previous = read(history)["counts"]
    except ValueError as exc:
        return result(issues=[issue("log.unavailable",observed=str(exc),status="inconclusive")])
    counts = {k:g["count"] for k,g in current.items()}
    if not args.dry_run:
        save(history,dict(counts=counts))
    groups = []
    for key, row in current.items():
        change = None if previous is None else ("existing" if key in previous else "new")
        groups.append(dict(row,id=key,change=change,previous=(previous or {}).get(key,0)))
    groups.sort(key=lambda g:(g["kind"]!="error",g["change"]=="existing",
                              not (g["source"] or {}).get("indexed"),g["log_line"]))
    issues = []
    for row in groups:
        src = row["source"] or {}
        issues.append(issue("log."+row["kind"],src.get("file",""),src.get("symbol"),
                            observed=row["message"],status="failed" if row["kind"]=="error" else "warning",
                            measurements=dict(count=row["count"],line=src.get("line"),change=row["change"],
                                              indexed=src.get("indexed",False),log_line=row["log_line"]),
                            action="Inspect the indicated frame" if src else "Inspect log line"))
    cleared = sorted((previous or {}).keys()-current.keys())
    size = file.stat().st_size
    return result(dict(groups=len(current),occurrences=sum(counts.values()),
                       errors=sum(g["count"] for g in groups if g["kind"]=="error"),
                       indexed_groups=sum(bool((g["source"] or {}).get("indexed")) for g in groups),
                       new=None if previous is None else len(current.keys()-previous.keys()),
                       existing=None if previous is None else len(current.keys() & previous.keys()),
                       cleared=None if previous is None else len(cleared),current_bytes=size,
                       log_bytes=size+(baseline.stat().st_size if baseline else 0)),
                  issues,dict(groups=groups,cleared_ids=cleared))

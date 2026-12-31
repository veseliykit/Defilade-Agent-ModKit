"""Versioned author observations kept separate from reflected declarations."""
from pathlib import Path
import os
import re

from . import engine, godot
from .core import digest, inside, issue, need, read, result, save
from .intelligence import now


def add_commands(modes):
    for mode in ("learn", "explain"):
        p = modes.add_parser(mode)
        p.add_argument("topic")
        p.add_argument("--game", type=Path, help="check the installed host without launching it")
        if mode == "learn":
            p.add_argument("--ref", action="append", required=True, help="exact declaration ID")
            p.add_argument("--note", required=True)
            p.add_argument("--example", help="workspace-relative source")
            p.add_argument("--evidence", help="workspace-relative test output")
        else:
            p.add_argument("--limit", type=int, default=5)
            p.add_argument("--offset", type=int, default=0)


def record_file(root, name):
    file = inside(root, name)
    need(file.is_file(), "missing knowledge attachment")
    return {"file": name, "sha": digest(file)}


def process(root, args):
    topic = args.topic.strip().casefold()
    need(re.fullmatch(r"[\w.-][\w .-]{0,79}", topic), "invalid topic")
    key, data = engine.fetch(root, "current")
    path = inside(root, engine.STORE + "/knowledge.json")
    cards = read(path) if path.is_file() else {}
    manifest = inside(root, engine.STORE + "/host.json")
    host = read(manifest) if manifest.is_file() else {}
    status = "unchecked"
    issues = []
    if args.game or os.getenv("MODKIT_DEFILADE") or inside(root,"modkit.godot.json").is_file():
        signature = engine.host_signature(godot.install(root, args))
        status = "current" if host.get("identity")==signature and host.get("snapshot")==key else "changed"
        if status=="changed":
            issues.append(issue("knowledge.host_changed", status="inconclusive",
                                action="Run engine snapshot --reuse with --game, then engine diff"))
    metrics = dict(topic=topic, snapshot=key, game=data["game"], host=status, game_runs=0)
    if args.mode=="learn":
        if issues:
            return result(metrics, issues)
        refs = sorted(set(args.ref))
        need(0<len(refs)<=32 and all(r in data["members"] for r in refs), "unknown or excessive refs")
        need(0<len(args.note.strip())<=1200, "expected a short note")
        entry = dict(snapshot=key, refs=refs, note=args.note.strip(), host=host.get("identity"))
        for field in ("example","evidence"):
            value = getattr(args,field)
            if value:
                entry[field] = record_file(root, value)
        items = cards.setdefault(topic, [])
        new = not any(all(row.get(k)==entry.get(k) for k in ("snapshot","refs","note","example","evidence","host"))
                      for row in items)
        if new and not args.dry_run:
            items.insert(0,dict(entry, at=now()))
            save(path, cards)
        return result(dict(metrics,added=int(new and not args.dry_run), dry_run=args.dry_run))

    rows = []
    table = data["members"]
    old = {key:data}
    for row in cards.get(topic, []):
        version = row["snapshot"]
        if version not in old:
            old[version] = engine.fetch(root, version)[1]
        previous = old[version]
        changed = [r for r in row["refs"] if table.get(r)!=previous["members"].get(r)]
        missing = []
        for field in ("example","evidence"):
            if field in row:
                ref = row[field]
                f = inside(root,ref["file"])
                if not f.is_file() or digest(f)!=ref["sha"]:
                    missing.append(field)
        reasons = []
        if changed: reasons.append("declaration")
        if missing: reasons.extend(missing)
        if version!=key: reasons.append("snapshot")
        if status=="changed" or row.get("host") and row["host"]!=host.get("identity"): reasons.append("host")
        rows.append(dict(row, game=previous["game"], stale=reasons, changed=changed))
    refs = list(dict.fromkeys(r for row in rows for r in row["refs"]))
    # Related declarations are a useful fallback before the first note.
    if not refs:
        refs = sorted((k for k in table if topic in k.casefold()),
                      key=lambda k:(table[k][1].casefold()!=topic,len(k),k))
    need(1<=args.limit<=20 and args.offset>=0,"invalid page")
    def describe(ref):
        return [ref, engine.signature(table[ref])[:420] if ref in table else "removed"]
    end = args.offset+args.limit
    page = rows[args.offset:end]
    metrics.update(notes=len(rows), stale=sum(bool(x["stale"]) for x in rows), declarations=len(refs),
                   matches=[describe(r) for r in refs[args.offset:end]],
                   observations=[dict(note=x["note"],game=x["game"],stale=x["stale"],
                                      **{f:x[f]["file"] for f in ("example","evidence") if f in x}) for x in page])
    if end<max(len(rows),len(refs)):metrics["next_offset"]=end
    if not refs:issues.append(issue("knowledge.unknown",status="warning",obj=topic))
    if metrics["stale"]:issues.append(issue("knowledge.review",status="warning",observed=metrics["stale"]))
    return result(metrics,issues,dict(history=rows,refs=refs))

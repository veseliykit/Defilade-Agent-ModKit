"""Small, conservative GDScript call index. No source lines are persisted."""
from collections import defaultdict
from pathlib import Path
import re

from .core import inside, issue, need, result
from .intelligence import LITERALS, expand, load, stamp, walk

CALL = re.compile(r"\b((?:[A-Za-z_]\w*\.)+)([A-Za-z_]\w*)\s*\(")
LOAD = re.compile(r'\b(\w+)\s*:?=\s*(?:\w+\.)*(?:load_script|load|preload)\(\s*["\']([^"\']+\.gd)["\']\s*\)')
NEW = re.compile(r"\b(\w+)\s*:?=\s*(\w+)\.new\(")
EVENT = re.compile(r'\b(\w+)\.(?:on|connect)\(\s*["\'](\w+)["\']\s*,\s*(\w+)')
IGNORE = {"new","get","has","set","append","erase","clear","size","duplicate","is_empty",
          "push_back","pop_back","get_meta","set_meta","add_child","queue_free","find","connect",
          "load_script","load","preload","emit","bind","call","call_deferred","callv"}


def facts(text, symbols):
    # Mask literal contents before finding calls. Inspect a load or subscription
    # only if its opening identifier was outside a comment/string.
    clean = LITERALS.sub(lambda m: re.sub(r"[^\n]", " ", m[0]), text)
    functions = {s[2]:(s[0],s[3]) for s in symbols if s[1]=="function"}
    owner, end = "", 0
    data = dict(loads=[], calls=[], events=[])
    for i,(raw,line) in enumerate(zip(text.splitlines(),clean.splitlines()),1):
        if i>end:owner=""
        if i in functions:owner,end=functions[i]
        for m in LOAD.finditer(raw):
            if line[m.start()].strip():
                data["loads"].append([m[1],m[2].removeprefix("res://"),i])
        for m in NEW.finditer(line):
            data["loads"].append([m[1],None,i,m[2]])
        for m in EVENT.finditer(raw):
            if line[m.start()].strip():data["events"].append([m[2],m[3],i])
        for m in CALL.finditer(line):
            name = m[2]
            if name in ("call","call_deferred","callv"):
                literal = re.match(r'\s*["\'](\w+)["\']',raw[m.end():])
                if literal:name=literal[1]
            if name not in IGNORE:
                data["calls"].append([owner,i,m[1][:-1],name])
    return data


def links(files, edges):
    names, methods, classes = defaultdict(set), defaultdict(set), defaultdict(set)
    for path,rec in files.items():
        names[Path(path).name].add(path)
        if "gd" not in rec:continue
        for sym,kind,*_ in rec["symbols"]:
            if kind=="function":methods[sym.rsplit(".",1)[-1]].add(path)
            if kind=="class":classes[sym].add(path)
    aliases = defaultdict(set)
    local = defaultdict(set)
    for path,rec in files.items():
        for key,ref,_,*source in rec.get("gd",{}).get("loads",[]):
            if ref:
                rel = (Path(path).parent/ref).as_posix()
                targets = {rel} if rel in files else {ref} if ref in files else names[Path(ref).name]
            else:
                targets = local[path,source[0]] or classes[source[0]]
            if len(targets)==1:
                local[path,key].update(targets)
                aliases[key].update(targets)
    calls = []
    for path,rec in files.items():
        for owner,line,receiver,method in rec.get("gd",{}).get("calls",[]):
            key = receiver.split(".")[-1]
            if key=="self":continue
            sources = local[path,key] if "." not in receiver or receiver.startswith("self.") else set()
            known = sources or classes[key] or aliases[key]
            possible = methods[method] & known if known else methods[method]
            if len(possible)!=1:continue
            dest = next(iter(possible))
            if dest==path:continue
            via = "binding" if sources or classes[key] else "alias" if known else "name"
            calls.append([path,owner,line,receiver,method,dest,via])
            # Name-only coincidences are hints, never validation dependencies.
            if via!="name":edges.setdefault(path,{}).setdefault(dest,via)
    return calls


def select(root,args):
    db=load(root)
    files=db["files"]
    q=args.query.casefold().strip()
    need(q and 1<=args.limit<=25 and 0<=args.depth<=6 and args.offset>=0,"invalid map request")
    names=[p for p in files if q in (p.casefold(),Path(p).name.casefold(),Path(p).stem.casefold())]
    functions=[(p,s[0],s[2]) for p,r in files.items() for s in r["symbols"]
               if s[1]=="function" and q in s[0].casefold()]
    focus=set(names or [p for p,s,_ in functions if q==s.casefold()] or
              [p for p in files if q in p.casefold()] or [p for p,_,_ in functions])
    need(focus,"unknown file or function")
    # Stamps reject a stale map without re-reading every source.
    source=Path(db["source"])
    current={f.relative_to(source).as_posix() for f in walk(source) if f.suffix.lower()==".gd"}
    need(current=={n for n in files if n.lower().endswith(".gd")},"script set changed, run index first")
    for p,r in files.items():
        if "gd" in r:
            f=inside(source,p)
            need(f.is_file() and list(stamp(f))==list(r["stamp"]),"source changed, run index first: "+p)
    edges=db["edges"]
    dependencies=sorted(set(expand(edges,focus,depth=args.depth))-focus)
    consumers=sorted(set(expand(edges,focus,True,args.depth))-focus)
    rows=[row for row in db["calls"] if row[0] in focus or row[5] in focus]
    if not names and any(n.casefold()==q for _,n,_ in functions):
        rows=[r for r in rows if q in (r[4].casefold(),r[1].casefold())]
    rows.sort(key=lambda r:(q not in (r[4].casefold(),r[1].casefold()),r[6]=="name",r[5] not in focus,r[0],r[2]))
    found=set()
    for c in db["components"].values():
        if focus.intersection(c["files"]):found.update(c.get("tests",[]))
    for p,r in files.items():
        if not (re.search(r"(^|/)(dev|tests?)/|test_|_test\.",p,re.I) or p.lower().endswith(".spec.gd")):continue
        if p in consumers or any(row[0]==p and row[5] in focus for row in rows):found.add(p)
    events=[[p,*event] for p in sorted(focus) for event in files[p].get("gd",{}).get("events",[])]
    declared=[[p,s[0],s[2]] for p in sorted(focus) for s in files[p]["symbols"] if s[1]=="function"]
    declared.sort(key=lambda r:(q not in r[1].casefold(),r[0],r[2]))
    groups=dict(files=sorted(focus),uses=dependencies,consumers=consumers,tests=sorted(found),
                methods=declared,calls=rows,events=events)
    end=args.offset+args.limit
    brief={k:v[args.offset:end] for k,v in groups.items() if v[args.offset:end]}
    brief["counts"]={k:len(v) for k,v in groups.items() if v}
    if max(map(len,groups.values()))>end:brief["next_offset"]=end
    return result(brief,details=groups)

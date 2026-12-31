"""Source and component index. Store symbols and edges, never whole source text."""
import ast
from collections import defaultdict, Counter
from datetime import datetime, timezone
from pathlib import Path
import re

from .core import digest, inside, issue, linked, need, read, relative, result, save, state

INDEX = ".modkit/intel.json"
REV = 5
CODE = {".gd",".py",".gdshader",".js",".cjs",".mjs",".txt"}
DATA = {".glb",".gltf",".blend",".bin",".json",".webp",".png",".jpg",".wav",".ogg",
        ".tres",".res",".tscn",".svg",".csv",".pck",".md",".toml",".cfg",".cmd",".ps1"}
SKIP = {"node_modules","__pycache__","dist","build","venv","logs"}
SYMBOL = re.compile(r"^([ \t]*)(?:static\s+)?(class_name|class|func|function)\s+([A-Za-z_]\w*)")
STRING = re.compile(r"""["']([^"'\\\r\n]{1,250})["']""")
MODES = ("get","search","function","class","dependencies","changes","history")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def stamp(f):
    st = f.stat()
    return [st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino]


def walk(folder):
    for f in sorted(folder.iterdir()):
        if f.name.startswith(".") or f.name.lower() in SKIP or f.name.endswith(".egg-info"):
            continue
        need(not linked(f), "index refuses file links and junctions")
        if f.is_dir():
            yield from walk(f)
        elif f.is_file() and f.suffix.lower() in CODE | DATA:
            yield f


LITERALS = re.compile(r'''(?s)""".*?"""|'{3}.*?'{3}|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|#[^\n]*''')


def gd_outline(text):
    """Hide comments, embedded shaders and continued expressions from block detection."""
    masked = LITERALS.sub(lambda m:" "+"\n"*m[0].count("\n"),text)
    depth, continued = 0, False
    for line in masked.splitlines():
        yield "" if continued or depth>0 else line
        depth = max(0,depth+sum(line.count(ch) for ch in "([{")-sum(line.count(ch) for ch in ")]}"))
        continued = line.rstrip().endswith("\\")


def symbols(text, suffix):
    items = []
    if suffix == ".py":
        module = ast.parse(text)

        def visit(node, prefix):
            for sub in ast.iter_child_nodes(node):
                if isinstance(sub, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                    key = prefix + sub.name
                    kind = "class" if isinstance(sub, ast.ClassDef) else "function"
                    start = min([sub.lineno]+[x.lineno for x in sub.decorator_list])
                    items.append([key, kind, start, sub.end_lineno])
                    visit(sub, key+".")
                else:
                    visit(sub, prefix)
        visit(module, "")
        return items
    lines = text.splitlines()
    outline = list(gd_outline(text)) if suffix in (".gd",".txt") else lines
    for i, line in enumerate(outline):
        match = SYMBOL.match(line)
        if not match:
            continue
        indent, keyword, name = match.groups()
        end = i+1
        if keyword == "class_name":
            end = len(lines)
        else:
            width = len(indent.expandtabs(4))
            for j in range(i+1, len(outline)):
                value = outline[j].expandtabs(4)
                if not value.strip():
                    if lines[j].strip() and not lines[j].lstrip().startswith("#"):
                        end = j+1
                    continue
                if len(value)-len(value.lstrip()) <= width:
                    if value.strip() in ("}", "};"):
                        end = j+1
                    break
                end = j+1
        kind = "class" if keyword.startswith("class") else "function"
        outer = [s for s in items if s[1]=="class" and s[2] < i+1 <= s[3]]
        if outer:
            name = outer[-1][0]+"."+name
        items.append([name,kind,i+1,end])
    return items


def collect(f, signature):
    rec = dict(stamp=signature, sha=digest(f), symbols=[], refs=[])
    ext = f.suffix.lower()
    if ext in CODE or f.name == "mod.json":
        if signature[0] > 4_194_304:
            rec["warning"] = "Source exceeds the 4 MiB parser limit"
        else:
            try:
                text = f.read_text(encoding="utf-8-sig")
                if ext == ".txt" and not re.search(r"(?m)^(?:extends |func |class_name )",text):
                    return rec
                rec["symbols"] = symbols(text, ext)
                if ext in (".gd",".txt",".py"):
                    if ext in (".gd",".txt"):
                        from .architecture import facts
                        rec["gd"]=facts(text,rec["symbols"])
                    text = LITERALS.sub(lambda m:"" if m[0].startswith("#") else m[0],text)
                refs = set()
                for s in STRING.findall(text):
                    if Path(s).suffix.lower() in CODE | DATA and not s.startswith("user://"):
                        refs.add(s.removeprefix("res://"))
                for label in re.findall(r"""_source\(\s*["']([\w-]+)["']\s*\)""",text):
                    refs.add(label+".glb")
                if ext == ".py":
                    for module in re.findall(r"(?m)^\s*(?:from|import)\s+[.]*([\w.]+)",text):
                        refs.add(module.replace(".","/")+".py")
                if f.name == "mod.json":
                    manifest = read(f)
                    if "entry" not in manifest:
                        refs.add("main.gd")
                rec["refs"] = sorted(refs)
            except (ValueError, SyntaxError, UnicodeError):
                rec["warning"] = "Source could not be parsed"
    return rec


def source_file(root, snapshot, name):
    f = inside(Path(snapshot["source"]),name)
    need(f.is_file() and digest(f)==snapshot["files"][name]["sha"], "source changed, refresh index")
    return f


def load(root):
    path = inside(root,INDEX)
    need(path.is_file(), "run index first")
    db = read(path)
    need(db["schema"]==REV, "refresh index after an upgrade")
    return db


def graph(source, records, root):
    by_name = defaultdict(list)
    for n in records:
        by_name[Path(n).name].append(n)
    edges = defaultdict(dict)
    for n, rec in records.items():
        parent = Path(n).parent
        for raw in rec["refs"]:
            if (parent/raw).as_posix() in records:
                dst = (parent/raw).as_posix()
            elif raw in records:
                dst = raw
            else:
                options = by_name.get(Path(raw).name, [])
                if len(options) != 1:
                    continue
                dst = options[0]
            if dst != n:
                edges[n][dst] = "inferred"
    config = inside(source, "modkit.json")
    if config.exists():
        cfg = read(config)
        prefix = relative(cfg["mod"]) + "/"
        for label in ("dependencies","generated"):
            for name, refs in cfg.get(label,{}).items():
                for ref in refs:
                    target = ref if label=="generated" else prefix+ref
                    if prefix+name in records and target in records:
                        edges[prefix+name][target] = label
    file = inside(root,"modkit.intel.json")
    additions = read(file) if file.exists() else {}
    need(set(additions) <= {"components","edges"}, "unknown index customization")
    components = additions.get("components",{})
    for k, card in components.items():
        need(k and isinstance(card,dict) and set(card) <= {"files","tests","issues"},
             "invalid component fields")
        for a in ("files","tests","issues"):
            items = card.get(a,[])
            need(isinstance(items,list) and all(isinstance(z,str) for z in items), "invalid component list")
        need(card.get("files") and set(card["files"]) <= records.keys(), "unknown component file")
    for n, refs in additions.get("edges",{}).items():
        need(n in records and isinstance(refs,list) and set(refs) <= records.keys(), "unknown edge")
        for ref in refs:
            edges[n][ref] = "explicit"
    return dict(edges), components


def expand(edges, initial, reverse=False, depth=None):
    if reverse:
        back = defaultdict(set)
        for src, targets in edges.items():
            for dst in targets:
                back[dst].add(src)
        edges = back
    visited, frontier = set(initial), set(initial)
    while frontier and depth != 0:
        frontier = {v for n in frontier for v in edges.get(n,())} - visited
        visited |= frontier
        if depth is not None:
            depth -= 1
    return sorted(visited - set(initial))


def build_index(root, source=None, full=False, validate=False, dry=False, trust_stat=False):
    if source is not None:
        need(not root.resolve().is_relative_to((root/source).resolve()),
             "choose a separate --root outside --source")
    need(not trust_stat or (validate and not full),"--trust-stat requires incremental asset checks")
    target = inside(root, INDEX)
    old = read(target) if target.exists() else {}
    source = (root/source if source else Path(old.get("source",root))).resolve(strict=True)
    need(source.is_dir(), "expected source directory")
    need(not source.is_relative_to(inside(root,".modkit").resolve()),
         "source cannot be inside the generated output folder")
    need(source == root.resolve() or not root.resolve().is_relative_to(source),
         "external index workspace must sit outside source")
    need(not old or old.get("source")==str(source), "use a dedicated workspace for each source")
    previous = old.get("files",{})
    records, checks, problems = {}, {}, []
    counters = Counter()
    for f in walk(source):
        n = f.relative_to(source).as_posix()
        sig, before = stamp(f), previous.get(n)
        recheck = validate and not trust_stat and f.suffix.lower()==".glb"
        if before and sig == before["stamp"] and not full and not recheck and old.get("schema")==REV:
            info = before
            counters["unchanged"] += 1
        else:
            info = collect(f, sig)
            need(stamp(f)==sig, "input changed during indexing")
            counters["indexed"] += 1
            counters["bytes_hashed"] += sig[0]
        if "warning" in info:
            problems.append(issue("index.parse",n,observed=info["warning"],status="warning"))
        records[n] = info
    need(records, "no supported files found")
    edges, components = graph(source,records,root)
    from .architecture import links
    calls = links(records, edges)
    diff = dict(added=sorted(records.keys()-previous.keys()), removed=sorted(previous.keys()-records.keys()),
                modified=sorted(n for n,v in records.items() if n in previous and previous[n]["sha"]!=v["sha"]))
    delta = set(sum(diff.values(),[]))
    diff["affected"] = sorted(set(expand(edges,delta,True)) |
                              set(expand(old.get("edges",{}),delta,True)))
    glbs = [n for n in records if n.lower().endswith(".glb")]
    if validate:
        from .project import environment
        from .asset import asset
        env = environment()
        if not glbs:
            problems.append(issue("index.no_models",expected="one or more GLBs",status="skipped"))
    for n in glbs:
        last = old.get("checks",{}).get(n)
        if not validate:
            if last and last["sha"] == records[n]["sha"]:
                checks[n] = last
            continue
        if (not full and last and last["sha"]==records[n]["sha"] and last["env"]==env
                and last["metrics"].get("khronos") in ("passed","warning")
                and last["status"] in ("passed","warning")):
            check = last
            counters["reused"] += 1
        else:
            r = asset(source/n, {})
            need(stamp(source/n)==records[n]["stamp"],"input changed during validation")
            for row in r["issues"]:
                row["file"] = n
            check = dict(status=state(r),issues=r["issues"],metrics=r["metrics"],
                         at=now(),env=env,sha=records[n]["sha"])
            counters["processed"] += 1
        checks[n] = check
        problems.extend(check["issues"])
    db = dict(schema=REV,source=str(source),at=now(),files=records,edges=edges,changes=diff,
              components=components,checks=checks,calls=calls)
    if not dry:
        save(target,db)
    syms = [s for rec in records.values() for s in rec["symbols"]]
    return result(dict(files=len(records),glbs=len(glbs),functions=sum(s[1]=="function" for s in syms),
                       classes=sum(s[1]=="class" for s in syms),edges=sum(map(len,edges.values())),
                       changed=len(delta),affected=len(diff["affected"]),indexed=counters["indexed"],
                       unchanged=counters["unchanged"],bytes_hashed=counters["bytes_hashed"],
                       processed=counters["processed"],reused=counters["reused"],dry_run=dry),
                  problems,dict(changes=diff,checks=checks,edges=edges))


def match(db, key):
    records = db["files"]
    if key in records:
        return [key]
    folded = key.casefold()
    for name, card in db["components"].items():
        if name.casefold()==folded:
            return card["files"]
    return sorted(n for n in records if folded in (Path(n).name.casefold(),Path(n).stem.casefold()))


def locate(db, name, line):
    paths = match(db,name)
    if len(paths)!=1:
        return None, None
    n = paths[0]
    syms = [s for s in db["files"][n]["symbols"] if s[2]<=line<=s[3]]
    return n, (syms[-1][0] if syms else None)


def decisions(root):
    path = inside(root,".modkit/decisions.json")
    return read(path).get("entries",[]) if path.is_file() else []


def decide(root, key, note, dry):
    db = load(root)
    names = match(db,key)
    need(names and note.strip() and len(note)<=500, "expected indexed component and 1-500 character note")
    need(all(stamp(inside(Path(db["source"]),n))==db["files"][n]["stamp"] for n in names),
         "source changed, refresh index")
    entries = decisions(root)
    rev = {n:db["files"][n]["sha"][:16] for n in names}
    entry = dict(component=key,note=note.strip(),revision=rev)
    duplicate = bool(entries and all(entries[-1].get(k)==v for k,v in entry.items()))
    if not duplicate and not dry:
        entries.append(dict(entry, at=now()))
        save(inside(root,".modkit/decisions.json"),dict(entries=entries))
    return result(dict(component=key,duplicate=duplicate,entries=len(entries),dry_run=dry))


def preview(rows, limit=8):
    return {"count":len(rows),"items":rows[:limit]}


def context(root, args):
    db = load(root)
    words = args.query
    mode = words[0] if words[0] in MODES else "get"
    if words[0] in MODES:
        words = words[1:]
    need(len(words)==(0 if mode=="changes" else 2 if mode in ("class","function") else 1),
         "expected a component or file and symbol")
    if mode=="changes":
        return result({k:preview(v,4) for k,v in db["changes"].items()},details=db["changes"])
    key = words[0]
    if mode=="search":
        hits = [[n,sym[0],sym[1],sym[2]] for n,rec in db["files"].items()
                for sym in rec["symbols"] if key.casefold() in sym[0].casefold()]
        return result(preview(hits),details={"hits":hits})
    names = match(db,key)
    if mode=="history":
        rows = [r for r in decisions(root) if r["component"].casefold()==key.casefold()
                or set(names).intersection(r["revision"])]
        return result(dict(count=len(rows),latest=[dict(at=r["at"],note=r["note"]) for r in rows[-3:]]),
                      details={"entries":rows})
    if not names:
        return result(issues=[issue("index.not_found",key,expected="indexed file or component",
                                    action="Refresh index or use the exact relative path")])
    if mode in ("function","class"):
        found = [(n,s) for n in names for s in db["files"][n]["symbols"]
                 if s[1]==mode and words[1] in (s[0],s[0].split(".")[-1])]
        if len(found)!=1:
            return result(issues=[issue("symbol.ambiguous" if found else "symbol.missing",key,words[1],
                                        "one definition",len(found),action="Use exact path and qualified name")])
        n, (symbol,_,start,end) = found[0]
        f = source_file(root,db,n)
        lines = f.read_text(encoding="utf-8-sig").splitlines()[start-1:end]
        need(0<=args.offset<len(lines) and 1<=args.limit<=200, "invalid line offset or limit")
        selected = lines[args.offset:args.offset+args.limit]
        body = "\n".join(selected)
        return result(dict(file=n,symbol=symbol,start=start,end=end,offset=args.offset,
                           more=args.offset+len(selected)<len(lines),text=body),
                      details={"range":[start,end],"lines":lines})
    stale = []
    for name in names:
        f = inside(Path(db["source"]),name)
        if not f.is_file() or stamp(f)!=db["files"][name]["stamp"]:
            stale.append(issue("index.stale",name,status="inconclusive",action="Refresh index"))
    edges = db["edges"]
    depth = None if args.transitive else 1
    outgoing = expand(edges,names,False,depth)
    incoming = expand(edges,names,True,depth)
    graph_details = dict(files=names,dependencies=outgoing,consumers=incoming)
    if mode=="dependencies":
        return result(dict(dependencies=preview(outgoing),consumers=preview(incoming)),
                      stale,graph_details)
    info = next((v for k,v in db["components"].items() if k.casefold()==key.casefold()),{})
    syms = [s[0] for n in names for s in db["files"][n]["symbols"]]
    status = {n:db["checks"][n]["status"] for n in names if n in db["checks"]}
    history = [r for r in decisions(root) if set(names).intersection(r["revision"])]
    view = dict(component=key,files=preview(names,6),symbols=preview(syms,10),
                dependencies=preview(outgoing,5),consumers=preview(incoming,5),
                indexed_at=db["at"],last_glb_checks=dict(list(status.items())[:5]),
                tests=info.get("tests",[])[:4],known_issues=info.get("issues",[])[:4],
                decisions=len(history),last_decision=history[-1]["note"][:180] if history else None)
    return result(view,stale,dict(**graph_details,symbols=syms,checks=status,annotations=info))

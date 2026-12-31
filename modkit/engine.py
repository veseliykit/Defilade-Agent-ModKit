"""Local declaration index for the installed SDK, loaded game scripts and Godot classes."""
from collections import Counter, defaultdict
from copy import copy
from hashlib import sha256
from pathlib import Path
import re

from . import godot
from .core import blocked, compact, digest, inside, issue, need, read, result, save
from .intelligence import LITERALS, expand, load, source_file, walk

STORE = ".modkit/engine"
SCHEMA = 1
SCOPE = ("sdk","event","game","godot")
RULES = "modkit.engine.json"


def add_commands(sub):
    group = sub.add_parser("engine",help="query local runtime declarations and compare snapshots")
    modes = group.add_subparsers(dest="mode",required=True)
    for mode in ("snapshot","inspect","search","events","related","capabilities","diff"):
        p = modes.add_parser(mode)
        if mode=="snapshot":
            p.add_argument("--game",type=Path)
            p.add_argument("--timeout",type=int,default=150)
            p.add_argument("--refresh-pack",action="store_true")
            p.add_argument("--script",action="append",help="also reflect a trusted scripts/...gd game class (repeatable)")
            p.add_argument("--reuse",action="store_true",dest="reuse",
                           help="reuse current snapshot if SDK digests and game file stamps match")
            continue
        p.add_argument("--snapshot",default="current",help="current, previous or a snapshot id")
        if mode in ("search","related"):
            p.add_argument("query")
        elif mode=="inspect":
            p.add_argument("query",nargs="*")
        elif mode=="events":
            p.add_argument("query",nargs="?",default="")
        if mode in ("search","related","inspect"):
            p.add_argument("--scope",choices=SCOPE)
            p.add_argument("--kind",choices=("method","signal","property","event","enum"))
        if mode=="diff":
            p.add_argument("--against",default="previous")
        if mode!="capabilities":
            p.add_argument("--limit",type=int,default=8)
            p.add_argument("--offset",type=int,default=0)
    from . import knowledge
    knowledge.add_commands(modes)
    compat = sub.add_parser("compatibility",help="review indexed GDScript against engine declarations")
    modes = compat.add_subparsers(dest="mode",required=True)
    for name in ("check","report"):
        p = modes.add_parser(name)
        p.add_argument("--snapshot",default="current")
        p.add_argument("--against",help="also check changes from this snapshot")
        p.add_argument("--receiver",default="api",help="GDScript SDK receiver identifier")


def events(text):
    """Only parse the installed SDK's built-in event catalogue, never literal values."""
    lines = text.splitlines()
    active = False
    found = {}
    for line in lines:
        if re.fullmatch(r"\s*#\s*Built-in events:\s*",line,re.I):
            active = True
            continue
        if not active:
            continue
        m = re.fullmatch(r'\s*#\s*"(\w+)"\s*\(([^()]*)\)\s*',line)
        if not m:
            break
        name,params = m.groups()
        args = [s.strip().replace(" ","") for s in params.split(",") if s.strip()]
        found["event."+name] = ["event",name,args,"void",0,False]
    return found


def snapshot_data(raw,metrics,header):
    rows = events(header)
    sections = raw["sections"]
    need(raw.get("in_match") is False and sections.get("sdk") and
         any(s.startswith("game/") for s in sections),"missing offline runtime inventory")
    for owner,items in sections.items():
        need(owner=="sdk" or owner.startswith(("game/","godot/")),"unexpected owner")
        for entry in sorted(items,key=compact):
            kind,name,params,value,defaults,variadic = entry
            need(kind in ("method","signal","property") and name.isidentifier()
                 and isinstance(params,list) and isinstance(value,str)
                 and type(defaults) is int and 0<=defaults<=len(params) and type(variadic) is bool,
                 "invalid runtime declaration")
            key = owner+"."+("" if owner=="sdk" else kind+".")+name
            base = key
            suffix = 1
            while key in rows and rows[key]!=entry:
                suffix += 1
                key = base+"#"+str(suffix)
            rows[key] = entry
    for owner, enums in raw.get("enums",{}).items():
        need(owner in sections,"unexpected enum owner")
        for name,values in enums.items():
            need(name.isidentifier() and 0<len(values)<=512 and
                 all(k.isidentifier() and type(v) is int for k,v in values.items()),"invalid enum")
            rows[owner+".enum."+name]=["enum",name,[],compact(values),0,False]
    need("sdk.get_game" in rows and "sdk.get_camera" in rows,"incomplete SDK reflection")
    return dict(schema=SCHEMA,game=metrics["game"],godot=metrics["engine"],sdk=raw["sdk"],
                api=raw["api_version"],bases=raw["bases"],members=rows)


def fingerprint(data):
    return sha256(compact(data).encode()).hexdigest()[:20]


def store(root,data):
    key = fingerprint(data)
    path = inside(root,STORE+"/history.json")
    history = read(path)["ids"] if path.exists() else []
    file = inside(root,STORE+"/"+key+".json")
    if file.exists():
        need(read(file)==data,"existing snapshot has changed")
    else:
        save(file,data)
    if not history or history[0]!=key:
        history.insert(0,key)
        save(path,dict(ids=history))
    return key,history[1] if len(history)>1 else None


def fetch(root,which):
    if which in ("previous","current"):
        path = inside(root,STORE+"/history.json")
        need(path.is_file(),"run engine snapshot first")
        ids = read(path)["ids"]
        index = int(which=="previous")
        need(len(ids)>index,"no previous distinct snapshot, provide --against ID")
        which = ids[index]
    need(re.fullmatch(r"[a-f0-9]{20}",which),"invalid snapshot id")
    f = inside(root,STORE+"/"+which+".json")
    need(f.is_file(),"unknown snapshot id")
    data = read(f)
    need(data["schema"]==SCHEMA and fingerprint(data)==which,"snapshot integrity failure")
    return which,data


def scope(key):
    return re.split(r"[./]",key,maxsplit=1)[0]


def overview(key,data):
    rows = data["members"]
    return dict(snapshot=key,game=data["game"],engine=data["godot"],sdk=data["sdk"],api=data["api"],
                declarations=len(rows),scopes=dict(Counter(scope(k) for k in rows)),
                kinds=dict(Counter(v[0] for v in rows.values())),scene="startup",game_runs=0)


def host_signature(host):
    versions = []
    for name in (*godot.HOST,godot.PACK):
        st = inside(host,name).stat()
        versions.append((st.st_size,st.st_mtime_ns))
    sdk = [digest(inside(host,"mods/DefiladeSE/"+s)) for s in godot.SDK]
    return fingerprint([SCHEMA,versions,sdk,digest(Path(__file__).with_name("runtime.gd"))])


def capture(root,args):
    run = copy(args)
    run.mode = "doctor"
    host = godot.install(root,run)
    signature_id = host_signature(host)
    manifest = inside(root,STORE+"/host.json")
    last=read(manifest) if manifest.is_file() else {}
    run.script=sorted(set(getattr(args,"script",None) or last.get("scripts",[])))
    need(len(run.script)<=64 and all(re.fullmatch(r"scripts/(?:[\w-]+/)*[\w-]+\.gd",p) for p in run.script),
         "expected up to 64 trusted game script paths under scripts/")
    if args.reuse and not args.refresh_pack and not args.dry_run and manifest.is_file():
        if last.get("identity")==signature_id and run.script==last.get("scripts",[]):
            key,data = fetch(root,"current")
            if last.get("snapshot")==key:
                return result(dict(overview(key,data),reused=1,processed=1,
                                   original_status=last["status"]))
    sdk = inside(host,"mods/DefiladeSE/core/DefiladeAPI.gd")
    header = sdk.read_text(encoding="utf-8-sig")
    r = godot.process(root,run,inventory=True)
    raw = r["details"].pop("inventory",None)
    if args.dry_run or blocked(r):
        return r
    m = r["metrics"]
    if not raw or signature_id!=host_signature(host):
        r["issues"].append(issue("engine.capture",status="inconclusive",action="Check SDK and retry"))
        return r
    missing=set(run.script)-{p[5:] for p in raw["sections"] if p.startswith("game/")}
    if missing:
        r["issues"].extend(issue("engine.resource_missing",obj=p,status="inconclusive") for p in sorted(missing))
        return r
    data = snapshot_data(raw,m,header)
    key,previous = store(root,data)
    r["metrics"] = dict(overview(key,data),previous=previous,processed=1,reused=0)
    for k in ("game_runs","game_ms","staging_ms","errors","log_bytes","pack_copied"):
        r["metrics"][k] = m[k]
    if not any(k.startswith("event.") for k in data["members"]):
        r["issues"].append(issue("engine.events",status="warning",observed="no SDK event catalogue"))
    save(manifest,dict(snapshot=key,identity=signature_id,scripts=run.script,
                       status="warning" if r["issues"] else "passed"))
    return r


def signature(entry):
    kind,name,params,value,n,varargs = entry
    if kind in ("property","enum"):
        return value
    args = [p+("?" if i>=len(params)-n else "") for i,p in enumerate(params)]
    if varargs:
        args.append("...")
    return "("+", ".join(args)+") -> "+value


def changes(old,new):
    a,b = old["members"],new["members"]
    delta = {}
    for key in sorted(a.keys()|b.keys()):
        if a.get(key)!=b.get(key):
            delta[key] = dict(change="added" if key not in a else "removed" if key not in b else "changed",
                              before=signature(a[key]) if key in a else None,
                              after=signature(b[key]) if key in b else None)
    for owner in sorted(old["bases"].keys()|new["bases"].keys()):
        before,after = old["bases"].get(owner),new["bases"].get(owner)
        if before!=after:
            delta[owner+".base"] = dict(change="base",before=before,after=after)
    return delta


def page(items,args):
    need(1<=args.limit<=40 and args.offset>=0,"use a limit of 1..40 and nonnegative offset")
    end = args.offset+args.limit
    return dict(total=len(items),next_offset=end if end<len(items) else None,
                matches=items[args.offset:end])


def search(data,args):
    table = data["members"]
    terms = [v.strip().lower() for v in args.query] if args.mode=="inspect" else []
    need(len(terms)<=40 and all(terms),"inspect accepts up to 40 identifiers")
    query = "" if terms else args.query.strip().lower()
    need(query or terms or args.mode=="events","nonempty search term required")
    linked_types = set()
    if args.mode=="related":
        classes = set(data["bases"]) | {k.rsplit(".",2)[0] for k in table if k.startswith("godot/")}
        for owner,entry in table.items():
            if query in (owner.lower(),entry[1].lower()):
                for v in [entry[3]]+[a.split(":")[-1] for a in entry[2]]:
                    if "godot/"+v in classes:
                        linked_types.add(v)
    only = "event" if args.mode=="events" else getattr(args,"scope",None)
    kind = getattr(args,"kind",None)
    hits = []
    for key,row in table.items():
        origin = scope(key)
        if (only and only!=origin) or (kind and kind!=row[0]):
            continue
        name = row[1].lower()
        exact = (key.lower() in terms or name in terms) if terms else (key.lower()==query or name==query)
        relates = query in key.lower()
        reason = "name"
        if not relates and args.mode=="related":
            if key.rsplit(".",2)[0] in {"godot/"+v for v in linked_types}:
                reason = "type member"
            elif row[3] in linked_types or any(a.split(":")[-1] in linked_types for a in row[2]):
                reason = "shared type"
            elif query in signature(row).lower():
                reason = "signature"
            elif query in data["bases"].get(key.rsplit(".",2)[0],"").lower():
                reason = "base"
            else:
                continue
        elif not relates:
            continue
        if args.mode=="inspect" and not exact:
            continue
        item = dict(id=key,signature=signature(row))
        if args.mode=="related":
            item["via"] = reason
        if args.mode=="inspect":
            item["kind"] = row[0]
            item["base"] = data["bases"].get(key.rsplit(".",2)[0])
        rank = (not exact,origin not in ("sdk","event"),query not in name,name.startswith("_"),
                reason!="signature" and query not in name,len(name),key)
        if terms:
            rank = (terms.index(key.lower()) if key.lower() in terms else terms.index(name),key)
        hits.append((rank,item))
    return [item for _,item in sorted(hits)]


def capabilities(data):
    methods = ["get_game","get_camera","get_vehicles","get_player_team","register_hotkey",
               "watch_nodes","add_overlay","is_in_match","is_online_mp","load_gltf","on"]
    keys = ["sdk."+n for n in methods]+["event."+n for n in
            ("match_started","match_ended","vehicle_spawned","node_removed","tick")]
    return {k:k in data["members"] for k in keys}


def references(text,receiver):
    """Match direct SDK calls, ignoring comments and string contents. No evaluation."""
    masked = LITERALS.sub(lambda m:re.sub(r"[^\n]"," ",m.group()),text)
    calls = re.compile(r"\b"+re.escape(receiver)+r"\s*\.\s*(\w+)\s*\(")
    for m in calls.finditer(masked):
        name = m[1]
        line = masked.count("\n",0,m.start())+1
        yield "sdk."+name,line
        if name=="on":
            literal = re.match(r"""\s*(["'])(\w+)\1\s*,""",text[m.end():])
            yield "event."+(literal[2] if literal else "?"),line


def consumers(root,receiver):
    need(receiver.isidentifier(),"receiver must be an identifier")
    db = load(root)
    scripts = {n for n in db["files"] if n.endswith(".gd")}
    folder = Path(db["source"])
    need(scripts,"index a mod with GDScript first")
    need({f.relative_to(folder).as_posix() for f in walk(folder) if f.suffix==".gd"}==scripts,
         "script set changed, refresh index")
    refs = defaultdict(list)
    for name in sorted(scripts):
        text = source_file(root,db,name).read_text(encoding="utf-8-sig")
        for key,line in references(text,receiver):
            refs[key].append(dict(file=name,line=line))
    contract = inside(root,RULES)
    if contract.is_file():
        doc = read(contract)
        need(doc.keys()=={"requires"} and isinstance(doc["requires"],dict),"expected requires map")
        for name,ids in doc["requires"].items():
            need(name in scripts and isinstance(ids,list) and all(isinstance(k,str) and k for k in ids),
                 "unknown script or invalid requirements")
            for key in ids:
                refs[key].append(dict(file=name,line=None))
    return db,refs,len(scripts)


def compatibility(root,args,key,data):
    db,refs,count = consumers(root,args.receiver)
    previous = None
    diff = {}
    if args.against:
        previous,old = fetch(root,args.against)
        diff = changes(old,data)
    problems,files = [],set()
    for symbol,sites in sorted(refs.items()):
        status = "warning"
        if symbol not in data["members"]:
            label = "not_observed"
            if symbol=="event.?":
                label = "dynamic"
            elif symbol.startswith("sdk."):
                label,status = "missing","failed"
        elif symbol in diff and diff[symbol]["change"]=="changed":
            label = "signature"
        elif symbol.rsplit(".",2)[0]+".base" in diff:
            label = "base"
        else:
            continue
        files.update(site["file"] for site in sites)
        problems.append(issue("compatibility."+label,sites[0]["file"],obj=symbol,status=status,
                              observed=diff.get(symbol),measurements={"sites":len(sites),"line":sites[0]["line"]},
                              action="Review declaration, receiver and call sites"))
    if not refs:
        problems.append(issue("compatibility.unobserved",status="inconclusive",
                              action="Check --receiver or add modkit.engine.json requirements"))
    indirect = expand(db["edges"],files,reverse=True)
    stats = dict(snapshot=key,against=previous,game=data["game"],scripts=count,
                 references=sum(map(len,refs.values())),symbols=len(refs),affected=len(files),
                 consumers=len(indirect),review=sorted(files)[:5],basis="static")
    if args.mode=="report":
        stats["used"] = sorted(refs)[:20]
    return result(stats,problems,dict(references=dict(refs),affected=sorted(files),consumers=indirect))


def process(root,args):
    if args.family=="engine" and args.mode=="snapshot":
        return capture(root,args)
    if args.mode in ("learn","explain"):
        from . import knowledge
        return knowledge.process(root,args)
    key,data = fetch(root,args.snapshot)
    if args.family=="compatibility":
        return compatibility(root,args,key,data)
    metrics = dict(snapshot=key,game=data["game"])
    if args.mode=="inspect" and not args.query:
        return result(overview(key,data),details=dict(history=read(inside(root,STORE+"/history.json"))["ids"],
                                                      bases=data["bases"]))
    if args.mode=="capabilities":
        return result(dict(metrics,declared=capabilities(data),basis="declarations only"))
    if args.mode=="diff":
        prev,old = fetch(root,args.against)
        delta = changes(old,data)
        items = [dict(id=k,**v) for k,v in delta.items()]
        metrics.update(against=prev,from_game=old["game"],counts=dict(Counter(v["change"] for v in items)),
                       versions={k:[old[k],data[k]] for k in ("game","godot","sdk","api") if old[k]!=data[k]})
    else:
        items = search(data,args)
    metrics.update(page(items,args))
    if args.mode=="inspect":
        found = {value.lower() for row in items for value in (row["id"],data["members"][row["id"]][1])}
        missing = [v for v in args.query if v.lower() not in found]
        if missing:
            return result(metrics,[issue("engine.not_observed",obj=v,status="warning") for v in missing],
                          dict(matches=items))
    return result(metrics,details=dict(matches=items))

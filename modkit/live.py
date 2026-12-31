"""Private, file-only link to a disposable single-player game process."""
import os
import re
import secrets
import shutil
import subprocess
import time
from pathlib import Path
from contextlib import contextmanager
from . import godot
from .core import inside, need, read, save, result, issue, digest, blocked, files, atomic, compact
from .perf import compare, summarize, analyze, diff


def add_commands(sub):
    for group, modes in {
        "session":"start status reset stop clean",
        "runtime":"load validate capture unload tree properties camera selected snapshot diff",
        "trace":"start events stop analyze",
        "profile":"sample",
        "benchmark":"baseline candidate compare",
    }.items():
        ops = sub.add_parser(group).add_subparsers(dest="mode",required=True)
        for mode in modes.split():
            p = ops.add_parser(mode)
            p.add_argument("--timeout",type=int,default=150)
            if group=="session" and mode=="start":
                p.add_argument("--game",type=Path)
                p.add_argument("--mod",help="trusted local mod directory")
                p.add_argument("--adapter",help="trusted single-player fixture with prepare and evidence")
                p.add_argument("--audio", action="store_true", help="use system audio instead of the silent test driver")
                p.add_argument("--idle",type=int,default=420)
                p.add_argument("--refresh-pack",action="store_true")
                p.set_defaults(expect=[],self_test=False)
            if mode=="load":
                p.add_argument("file")
            if mode=="validate":
                p.add_argument("--profile")
            if mode in ("sample","baseline","candidate"):
                p.add_argument("--frames",type=int,default=180)
                p.add_argument("--warmup",type=int,default=60)
                p.add_argument("--rounds",type=int,default=3)
                p.add_argument("--scope",choices=["game","model"],default="game")
            if group=="benchmark" or mode in ("snapshot","diff","analyze","capture") or group=="trace" and mode=="stop":
                p.add_argument("--name",default="default")
            if mode=="diff":
                p.add_argument("--against",required=True)
            if mode in ("tree","properties","snapshot"):
                p.add_argument("--scope",choices=["game","model"],default="game")
                p.add_argument("--limit",type=int,default=500)
                if mode=="properties":
                    p.add_argument("node",help="tree index path such as 0/1/2")


def label(name):
    need(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,62}",name),"unsafe record name")
    return name


@contextmanager
def lock(out):
    # The OS releases byte locks even on interrupted clients.
    import msvcrt
    with inside(out,"lock").open("a+b") as f:
        f.seek(0)
        try:
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        except OSError as e:
            raise RuntimeError("another client is busy") from e
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)


def launch(host, audio=False):
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    env = dict(os.environ,APPDATA=str(host),LOCALAPPDATA=str(host),USERPROFILE=str(host))
    cmd = [str(host/godot.HOST[0]),*([] if audio else ["--audio-driver","Dummy"]),"--log-file",str(host/"app.log"),
           "--windowed","--minimized","--resolution","1280x720","--disable-vsync",
           "--quit-after","300000","--","--modkit-local-review"]
    return subprocess.Popen(cmd,cwd=host,env=env,stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT,startupinfo=startup,
            creationflags=subprocess.CREATE_NO_WINDOW)


def locate(out,st):
    key = st["key"]
    need(re.fullmatch("[0-9a-f]{32}",key),"invalid session")
    host = inside(out,"s-"+key)
    bridge = inside(host,"mods/"+godot.BRIDGE)
    need(read(bridge/"request.json")["nonce"]==key,"stale session")
    return host,bridge


def logs(host):
    path = inside(host,"app.log")
    return path.read_text(encoding="utf-8",errors="replace") if path.is_file() else ""


def errors(host):
    return godot.split_shutdown(godot.diagnostics(logs(host)))[1]


def wait(path,host,timeout,proc=None):
    until = time.monotonic()+timeout
    while not path.exists():
        if time.monotonic()>until or proc and proc.poll() is not None:
            raise RuntimeError("session unavailable or timed out, inspect local diagnostics")
        if not path.exists() and (host/"mods"/godot.BRIDGE/"ended.json").is_file():
            raise RuntimeError("session has ended")
        time.sleep(0.035)
    return read(path)


def start(root,args,out,state,started=None):
    game = godot.install(root,args)
    mod = godot.trusted_mod(root,args)
    adapter = godot.resolve(root,args.adapter) if args.adapter else None
    need(not adapter or adapter.suffix==".gd","expected a trusted fixture script")
    need(30<=args.idle<=1800,"idle must be 30 to 1800 seconds")
    if args.dry_run:
        return result(dict(game_runs=0,mod=mod[0],fixture=bool(adapter)))
    if state.exists():
        old = read(state)
        _,b = locate(out,old)
        need((b/"ended.json").is_file() or time.time()>old["expires"],"stop the existing session first")
    begin = time.monotonic()
    pack,_ = godot.cached_pack(game,out.parent,args.refresh_pack)
    key = secrets.token_hex(16)
    host = inside(out,"s-"+key)
    host.mkdir()
    bridge = godot.stage(game,pack,host,mod,adapter,[],key)
    for script in ("live.gd","optimize.gd","static_cells.gd"):
        path = Path(__file__).with_name(script)
        if path.exists():
            shutil.copyfile(path,bridge/script)
    save(bridge/"request.json",dict(nonce=key,jobs=[],session=True,fixture=bool(adapter),idle=args.idle))
    proc = launch(host, audio=True) if getattr(args, "audio", False) else launch(host)
    if started is not None:started.append(proc)
    st = dict(key=key,mod=mod[0],fixture=digest(bridge/"adapter.gd") if adapter else None,
              expires=time.time()+args.idle+args.timeout, idle=args.idle, seq=0, model=None)
    try:
        ready = wait(bridge/"ready.json",host,args.timeout,proc)
        log = logs(host)
        check = godot.evaluate([],ready,key,log,None,[])
        need(not blocked(check) and ready.get("ready") is True,"session startup evidence missing")
        st.update(game=check["metrics"]["game"],engine=ready["engine"],
                  bridge=digest(bridge/"live.gd"),sdk=ready["sdk"],hardware=ready["hardware"])
        bad = errors(host)
        if bad:
            raise RuntimeError("runtime startup error: "+bad[0][:180])
        save(state,st)
    except Exception:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)
        save(bridge/"ended.json",{"reason":"startup failed"})
        raise
    return result(dict(game_runs=1,game_ms=round((time.monotonic()-begin)*1000,1),
                       game=st["game"],sdk=st["sdk"],mod=st["mod"],match=ready["match"],
                       fixture=bool(adapter),idle=args.idle),details={"ready":ready})


def check_response(rep,key,seq,op):
    need(rep.get("nonce")==key and rep.get("seq")==seq and rep.get("op")==op and
         rep.get("online") is False and rep.get("isolated") is True,"unverified session reply")
    if rep.get("error"):
        raise RuntimeError(str(rep["error"])[:180])
    return rep["data"]


def send(host,b,st,state,op,params,timeout,proc=None):
    seq = st["seq"]+1
    st.update(seq=seq,expires=time.time()+st["idle"]+timeout)
    save(inside(b,"call-%d.json"%seq),dict(nonce=st["key"],seq=seq,op=op,params=params))
    save(state,st)
    rep = wait(inside(b,"reply-%d.json"%seq),host,timeout,proc)
    return check_response(rep,st["key"],seq,op)

def cleanup(out,state,dry):
    """Prune only positively identified, closed, private session directories."""
    current=read(state)["key"] if state.is_file() else None
    removed=0
    size=0
    skipped=0
    for folder in out.glob("s-*"):
        if not re.fullmatch("s-[0-9a-f]{32}",folder.name):
            continue
        key=folder.name[2:]
        try:
            host,bridge=locate(out,{"key":key})
            marker=inside(bridge,"ended.json")
            ready=inside(bridge,"ready.json")
            if not marker.is_file() or read(marker).get("closed") is not True:
                skipped+=1
                continue
            if (read(ready).get("nonce")!=key or read(inside(bridge,"mod.json")).get("id")!=godot.BRIDGE
                    or host.resolve(strict=True).parent!=out.resolve(strict=True)
                    or time.time()-marker.stat().st_mtime<10):
                skipped+=1
                continue
            inventory=list(files(host))
            if not all(host.resolve() in f.resolve().parents for f in inventory):
                skipped+=1
                continue
            size+=sum(f.stat().st_size for f in inventory if f.name!=godot.PACK)
            if not dry:
                # The staged PCK is a link to the private cache, never to the install.
                if current==key:state.unlink()
                shutil.rmtree(host)
            removed+=1
        except (OSError,ValueError,KeyError):
            skipped+=1
    return result(dict(closed=removed,skipped=skipped,bytes_excluding_pack=size,dry_run=dry),
                  [issue("session.retained",status="warning",observed=skipped)] if skipped else [])


def process(root,args):
    out=inside(root,".modkit/godot/live")
    state=inside(out,"session.json")
    family,mode=args.family,args.mode
    name=label(getattr(args,"name","default"))
    need(5<=args.timeout<=600,"timeout out of range")
    def record(kind):
        return inside(out,kind+"-"+name+".json")
    if mode=="compare":
        need(not any(record(role+"-pending").exists() for role in ("baseline","candidate")),"incomplete comparison, repeat the failed measurement")
        return compare(read(record("baseline")),read(record("candidate")))
    if mode=="diff":
        return diff(read(inside(out,"snapshot-"+label(args.against)+".json")),read(record("snapshot")))
    if mode=="analyze":
        return analyze(read(record("trace")))
    params={}
    op=mode
    if mode in ("sample","baseline","candidate"):
        need(30<=args.frames<=5000 and 5<=args.warmup<=1000 and 1<=args.rounds<=12,
             "expected 30-5000 frames, 5-1000 warmup and 1-12 rounds")
        params=dict(frames=args.frames,warmup=args.warmup,rounds=args.rounds,scope=args.scope)
        op="sample"
    if mode in ("tree","properties","snapshot"):
        need(1<=args.limit<=20000,"invalid tree limit")
        params=dict(scope=args.scope,limit=args.limit)
        if mode=="properties":
            need(re.fullmatch(r"0(?:/[0-9]{1,6}){0,80}",args.node),"invalid node path")
            params["node"]=args.node
    if mode=="load":
        path=godot.resolve(root,args.file)
        info=godot.asset(path,{},check=False)
        need(not blocked(info) and path.suffix.lower()==".glb","expected self-contained GLB")
        params=dict(sha=digest(path))
    if mode=="validate":
        profile=read(root/args.profile) if args.profile else {}
        godot.validate_profile(profile,None,None)
        params=dict(profile=profile)
    if family=="trace":
        op="trace_"+mode
    if op=="clean" and args.dry_run:
        return cleanup(out,state,True)
    if args.dry_run:
        if family=="session" and mode=="start":
            return start(root,args,out,state)
        return result(dict(game_runs=0,operation=op,dry_run=True))
    if os.name!="nt":
        return result(issues=[issue("session.platform",expected="Windows",status="inconclusive")])
    out.mkdir(exist_ok=True,parents=True)
    with lock(out):
        if op=="clean":return cleanup(out,state,False)
        if family=="session" and mode=="start":
            return start(root,args,out,state)
        if not state.is_file():
            if op=="status":return result(dict(active=False))
            raise RuntimeError("no local session, run session start")
        st=read(state)
        host,b=locate(out,st)
        ended=inside(b,"ended.json")
        if ended.exists():
            if op in ("status","stop"):return result(dict(active=False))
            raise RuntimeError("expired session, start a new one")
        if mode=="load":
            staged=inside(b,params["sha"]+".glb")
            if not staged.exists():
                shutil.copyfile(path,staged)
            need(digest(staged)==params["sha"],"input changed")
        if op=="sample":
            need(bool(st["model"])==(args.scope=="model"),"scope must match the loaded preview, unload for game samples")
        if op=="sample" and family=="benchmark" and args.scope=="game":
            need(st["fixture"],"game comparison needs a trusted deterministic --adapter")
        if family=="benchmark":save(record(mode+"-pending"),dict(pending=True))
        started=time.monotonic()
        d=send(host,b,st,state,op,params,args.timeout)
        elapsed=round((time.monotonic()-started)*1000,1)
        if op in ("load","reset","unload","stop"):
            st["model"]=params.get("sha")
            save(state,st)
        err=errors(host)
        if err and op!="stop":
            return result(issues=[issue("session.engine",observed=err[0][:180],measurements={"count":len(err)})])
        m=dict(game_runs=0,game_ms=elapsed,processed=1)
        issues=[]
        if op=="selected" and not any(v is not None for v in d.get("fields",{}).values()):
            issues.append(issue("session.selection",status="inconclusive",action="No supported selection field in this mode"))
        if op=="stop":
            wait(ended,host,10)
            m.update(active=False)
            if err:
                issues.append(issue("session.engine",observed=err[0][:180]))
        elif op in ("load","validate"):
            for f in d["faults"]:
                issues.append(issue(f["code"],obj=f["object"],observed=f["observed"],expected=f["expected"]))
            need(d["meshes"] and d["triangles"],"missing geometry")
            if op=="load":
                need(info["metrics"]["triangles"]==d["triangles"],"import triangle mismatch")
            m.update(meshes=d["meshes"],triangles=d["triangles"],bones=d["bones"],clips=len(d["clips"]),
                     samples=sum(c["samples"] for c in d["clips"]))
        elif op=="capture":
            dest=inside(out,"capture-"+name+".png")
            raw=inside(b,"shot.png").read_bytes()
            need(raw.startswith(b"\x89PNG\r\n\x1a\n") and list(godot.struct.unpack(">II",raw[16:24]))==[d["width"],d["height"]],"bad capture")
            atomic(dest,raw)
            m.update(d,output=str(dest),rendered_views=1)
        elif op in ("snapshot","tree"):
            if op=="snapshot":save(record("snapshot"),d)
            m.update(nodes=len(d["tree"]),truncated=d["truncated"],first=d["tree"][:3])
        elif op in ("trace_stop","trace_events"):
            if op=="trace_stop":save(record("trace"),d)
            return analyze(d)
        elif op=="sample":
            receipt=summarize(d,params,st)
            if family=="benchmark":
                save(record(mode),receipt)
                record(mode+"-pending").unlink()
            m.update(receipt["summary"],samples=args.frames*args.rounds)
            d=receipt
        else:
            m.update(d)
        return result(m,issues,d)

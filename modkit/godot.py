"""Run a private copy of the user's Windows Defilade host and a local SDK probe."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import struct
import subprocess
import tempfile
import time

from . import __version__
from .asset import asset, profile
from .core import (blocked, compact, digest, files, finite, inside, issue, linked, need,
                   read, relative, result, save)
from .intelligence import load, source_file

BRIDGE = "modkit_preview"
PACK = "Defilade.pck"
HOST = ("Defilade.exe","steam_api64.dll","libgodotsteam.windows.template_release.x86_64.dll",
        "libsentry.windows.release.x86_64.dll")
SDK = ("core/DefiladeSE.gd","core/DefiladeAPI.gd","ui/ModMenu.gd")
RULES = {"required","parents","mounts","clip_count","clip","moving","fixed","targets","samples",
         "min_motion","tolerance","loop","materials","driver","probe","require_motion"}


def add_commands(sub):
    group = sub.add_parser("godot",help="exercise assets in the installed game's isolated offline process")
    modes = group.add_subparsers(dest="mode",required=True)
    for mode in ("doctor","inspect","validate","batch","preview"):
        cmd = modes.add_parser(mode)
        cmd.add_argument("--game",type=Path,help="trusted full Defilade folder with DefiladeSE")
        cmd.add_argument("--timeout",type=int,default=150,help="process timeout in seconds")
        cmd.add_argument("--refresh-pack",action="store_true",help="refresh private game pack copy")
        if mode!="doctor":
            cmd.add_argument("file",help="GLB or job manifest for batch")
            cmd.add_argument("--mod",help="also stage and run a trusted local mod directory")
            cmd.add_argument("--adapter",help="run a trusted local .gd test adapter with a probe profile")
            cmd.add_argument("--self-test",action="store_true",help="pass the staged mod's --ID-check flag")
            if mode!="preview":
                cmd.add_argument("--headless",action="store_true",help="only for a mod self-test that requires the dummy renderer")
            cmd.add_argument("--expect",action="append",default=[],help="require a literal mod log message")
            if mode!="batch":
                cmd.add_argument("--profile",help="runtime checks JSON")
        if mode=="preview":
            cmd.add_argument("--phase",type=float,default=0.25)
            cmd.add_argument("--view",choices=("hero","front","back","side","top"),default="hero")
            cmd.add_argument("--seconds",type=int,default=0,help="show a time-limited interactive window")


def install(root,args):
    location = args.game or os.getenv("MODKIT_DEFILADE")
    prefs = inside(root,"modkit.godot.json")
    if not location and prefs.is_file():
        location = read(prefs).get("game")
    need(location and Path(location).is_absolute(),"set --game or MODKIT_DEFILADE to a trusted full installation")
    game = Path(location).resolve(strict=True)
    need(not root.resolve().is_relative_to(game) and not game.is_relative_to(root.resolve()),
         "use a dedicated workspace outside the game installation")
    for path in (*HOST,PACK,*("mods/DefiladeSE/"+s for s in SDK)):
        name = inside(game,path)
        need(name.is_file() and name.stat().st_size>0,"missing game or DefiladeSE component "+path)
    return game


def cached_pack(game,out,refresh):
    src = game/PACK
    dest = inside(out,"pack/"+PACK)
    st = src.stat()
    if not refresh and dest.is_file():
        cached = dest.stat()
        if (cached.st_size,cached.st_mtime_ns)==(st.st_size,st.st_mtime_ns):
            return dest,False
    dest.parent.mkdir(parents=True,exist_ok=True)
    need(shutil.disk_usage(dest.parent).free>st.st_size+300_000_000,"insufficient space for private runtime")
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        staged = Path(tmp)/PACK
        shutil.copy2(src,staged)
        need(staged.stat().st_size==st.st_size and src.stat().st_mtime_ns==st.st_mtime_ns,
             "game data changed during copy")
        staged.replace(dest)
    return dest,True


def resolve(root,value,directory=False):
    need(isinstance(value,str) and value,"input path required")
    if value.startswith("@/"):
        db = load(root)
        key = relative(value[2:])
        if directory:
            p = inside(Path(db["source"]),key)
        else:
            need(key in db["files"],"missing indexed input")
            p = source_file(root,db,key)
    else:
        p = root/value
    need(not linked(p) and (p.is_dir() if directory else p.is_file()),"missing or linked input")
    return p.resolve()


def trusted_mod(root,args):
    need(not getattr(args,"headless",False) or getattr(args,"self_test",False),
         "--headless requires a cooperating mod and --self-test")
    if not getattr(args,"mod",None):
        need(not getattr(args,"expect",[]) and not getattr(args,"self_test",False),
             "self-tests and expectations require --mod")
        return None,None
    folder = resolve(root,args.mod,True)
    need(not root.resolve().is_relative_to(folder),"choose a separate workspace for staging")
    manifest = read(inside(folder,"mod.json"))
    mid = manifest.get("id","")
    need(isinstance(mid,str) and re.fullmatch("[a-z][a-z0-9_]{0,62}",mid) and mid!=BRIDGE,
         "invalid mod identifier")
    need(not manifest.get("depends"),"only a single independent mod can be staged")
    need(not args.self_test or args.expect,"supply at least one --expect for the self-test")
    need(all(s.strip() and len(s)<=200 for s in args.expect),"invalid log marker")
    return mid,folder


def validate_profile(p,mid,adapter):
    need(isinstance(p,dict) and p.keys()<=RULES,"unsupported Godot profile field")
    profile({k:v for k,v in p.items() if k not in ("clip","driver","probe","require_motion")})
    need(p.get("samples",9)<=121,"use 2 to 121 runtime samples")
    need(type(p.get("require_motion",False)) is bool,"boolean require_motion expected")
    for key in ("clip","probe"):
        need(key not in p or isinstance(p[key],str) and p[key].strip(),"invalid "+key)
    need("probe" not in p or adapter,"a probe needs an explicit --adapter")
    if "driver" in p:
        d = p["driver"]
        need(mid and isinstance(d,dict) and d.keys()=={"script","label","pivot"} and
             all(isinstance(s,str) and s.strip() for s in d.values()) and
             relative(d["script"]).endswith(".gd") and not p.get("clip"),
             "driver requires --mod and script, label, pivot fields without clip")


def plan(root,args,mid,folder,adapter):
    if args.mode=="doctor":
        return []
    if args.mode=="batch":
        doc = read(root/args.file)
        need(doc.keys()=={"jobs"} and isinstance(doc["jobs"],list) and 1<=len(doc["jobs"])<=64,
             "expected 1 to 64 runtime jobs")
        jobs = doc["jobs"]
    else:
        jobs = [dict(source=args.file,profile=args.profile or {})]
    prepared = []
    for i,job in enumerate(jobs):
        need(isinstance(job,dict) and "source" in job and job.keys()<={"source","profile"},
             "expected source and optional profile")
        p = job.get("profile",{})
        if isinstance(p,str):
            p = read(root/p)
        validate_profile(p,mid,adapter)
        if "driver" in p:
            name = p["driver"]["script"]
            need(inside(folder,name).is_file(),"driver file missing")
            p["driver"]["script"] = mid+"/"+name
        f = resolve(root,job["source"])
        r = asset(f,{},check=False)
        need(not blocked(r),"invalid self-contained GLB "+f.name)
        info = dict(index=i,source=f.as_posix(),profile=p,sha=digest(f),triangles=r["metrics"]["triangles"])
        if args.mode=="preview":
            need(finite(args.phase) and args.phase<=1 and 0<=args.seconds<=120,"invalid phase or duration")
            info["preview"] = {"phase":args.phase,"view":args.view,"seconds":args.seconds}
        prepared.append(info)
    need(not adapter or any("probe" in j["profile"] for j in prepared),"no adapter probe requested")
    return prepared


def stage(game,pack,host,mod,adapter,jobs,nonce):
    for name in HOST:
        shutil.copyfile(game/name,host/name)
    try:
        (host/PACK).hardlink_to(pack)
    except OSError:
        shutil.copyfile(pack,host/PACK)
    for name in SDK:
        rel = Path("mods/DefiladeSE")/name
        (host/rel).parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(game/rel,host/rel)
    mid,folder = mod
    if folder:
        for f in files(folder):
            dest = host/"mods"/mid/f.relative_to(folder)
            dest.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(f,dest)
    bridge = host/"mods"/BRIDGE
    bridge.mkdir()
    save(bridge/"mod.json",dict(id=BRIDGE,name="ModKit review",version=__version__,author="ModKit",
                               priority=990,entry="main.gd",depends=[mid] if mid else []))
    shutil.copyfile(Path(__file__).with_name("runtime.gd"),bridge/"main.gd")
    if adapter:
        shutil.copyfile(adapter,bridge/"adapter.gd")
        shutil.copyfile(Path(__file__).with_name("checks.gd"),bridge/"checks.gd")
    staged = []
    for job in jobs:
        path = Path(job["source"])
        target = bridge/"inputs"/job["sha"]/path.name
        if not target.is_file():
            target.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(path,target)
        need(digest(target)==job["sha"],"input changed during staging")
        staged.append(dict(job,source=target.as_posix()))
    save(bridge/"request.json",dict(nonce=nonce,jobs=staged))
    return bridge


def launch(host,args,mid):
    ui = args.mode=="preview"
    visible = ui and args.seconds>0
    cmd = [str(host/HOST[0]),"--audio-driver","Dummy","--log-file",str(host/"app.log"),
           "--max-fps","60","--quit-after",str(60*args.timeout)]
    # The retail host can fault during teardown with the dummy texture backend.
    # Only use it when the mod's own startup checks require it.
    if getattr(args,"headless",False):
        cmd.append("--headless")
    else:
        cmd.extend(["--windowed","--resolution","960x820" if ui else "640x480"])
        if not visible:
            cmd.append("--minimized")
    cmd.extend(["--","--modkit-local-review"])
    if getattr(args,"self_test",False):
        cmd.append("--"+mid+"-check")
    startup = subprocess.STARTUPINFO()
    if not visible:
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 0
    env = dict(os.environ,APPDATA=str(host),LOCALAPPDATA=str(host),USERPROFILE=str(host))
    return subprocess.run(cmd,cwd=host,env=env,capture_output=True,timeout=args.timeout,
                          creationflags=subprocess.CREATE_NO_WINDOW,startupinfo=startup)


def evaluate(jobs,response,nonce,log,mid,expect,headless=False):
    """Treat incomplete reports as unknown. Never infer a pass from process exit alone."""
    issues,details = [],[]
    counters = dict(game_runs=1,processed=0,clips=0,samples=0,triangles=0,models=0,
                    moving=0,travel_checks=0,adapter_checks=0,markers=0,rendered_views=0)
    def invalid(reason):
        return result(counters,[issue("godot.evidence",observed=reason,status="inconclusive",
                                       action="Check the host, SDK and game log diagnostics")])
    if (response.get("nonce")!=nonce or response.get("game") is not True
            or response.get("online") is not False or response.get("isolated") is not True):
        return invalid("no verified offline game scene in the private user directory")
    if not response.get("engine") or not response.get("display") or (response["display"]=="headless")!=headless:
        return invalid("unexpected Godot display mode")
    build = re.search(r"\[version\] v([\w.-]+)",log)
    if not build:
        return invalid("missing Defilade version")
    counters.update(game=build[1],engine=response["engine"],display=response["display"])
    rows = response.get("jobs")
    if not isinstance(rows,list) or len(rows)!=len(jobs):
        return invalid("incomplete job list")
    if mid:
        observed = {line.split("] ["+mid+"] ",1)[1].strip() for line in log.splitlines()
                    if "] ["+mid+"] " in line}
        for i,marker in enumerate(expect):
            if marker in observed:
                counters["markers"] += 1
            else:
                issues.append(issue("godot.marker",obj=i+1,expected="required mod log message",observed="missing"))
    for job,row in zip(jobs,rows):
        f = Path(job["source"])
        if (row.get("index")!=job["index"] or row.get("name")!=f.name or not isinstance(row.get("faults"),list)
                or not isinstance(row.get("clips"),list)):
            return invalid("mismatched job response")
        p = job["profile"]
        counters["processed"] += 1
        for error in row["faults"]:
            issues.append(issue(error["code"],f.name,error["object"],error["expected"],error["observed"],
                                measurements={"phase":error.get("phase"),"job":job["index"]}))
        if not row["faults"]:
            if not row.get("meshes") or not isinstance(row.get("triangles"),int):
                return invalid("missing mesh evidence")
            if row["triangles"]!=job["triangles"]:
                issues.append(issue("godot.triangles",f.name,expected=job["triangles"],observed=row["triangles"]))
            if "driver" in p and (len(row["clips"])!=1 or not row["clips"][0].get("yaw_verified")
                                  or len(row["clips"][0].get("travel",[]))!=4):
                return invalid("driver checks incomplete")
            if "probe" in p and not row.get("adapter",{}).get("checks"):
                return invalid("adapter checks missing")
            if ("driver" not in p and "clip" not in p and len(row["clips"])!=row.get("animations")):
                return invalid("not all runtime clips were sampled")
            if "clip" in p and (not row["clips"] or any(c.get("clip")!=p["clip"] for c in row["clips"])):
                return invalid("requested clip missing")
            if any(c.get("samples")!=p.get("samples",9) or len(c.get("trace",[]))!=p.get("samples",9)
                   or not c.get("tracks") or c.get("unresolved")!=[] for c in row["clips"]):
                return invalid("missing pose samples")
        for clip in row["clips"]:
            counters["clips"] += 1
            counters["samples"] += clip["samples"]
            counters["moving"] += len(clip["moving"])
            counters["travel_checks"] += len(clip.get("travel",[]))
        counters["adapter_checks"] += len(row.get("adapter",{}).get("checks",{}))
        counters["triangles"] += row.get("triangles",0)
        details.append(row)
    counters["models"] = len({j["sha"] for j in jobs})
    if len(rows)==1:
        row = rows[0]
        counters.update(meshes=row.get("meshes"),bones=row.get("bones"),model=row["name"],
                        max_end_delta=max((c["end_delta"] for c in row["clips"]),default=None))
    return result(counters,issues,dict(jobs=details))


def diagnostics(log):
    from .diagnostics import clean
    lines = log.splitlines()
    errors = []
    for line in lines:
        if re.match(r"^(?:(?:SCRIPT|SHADER|USER) )?(?:ERROR|FATAL):",line):
            errors.append(clean(line))
    return errors


def split_shutdown(errors):
    """Report Godot's exit-only resource census separately from runtime errors."""
    shutdown, failures = [], []
    for line in errors:
        if re.fullmatch(r"ERROR: \d+ resources still in use at exit \(run with --verbose for details\)\.",line):
            shutdown.append(line)
        else:
            failures.append(line)
    return shutdown,failures


def process(root,args,inventory=False):
    need(15<=args.timeout<=600,"timeout must be 15 to 600 seconds")
    game = install(root,args)
    mid,folder = trusted_mod(root,args)
    adapter = resolve(root,args.adapter) if getattr(args,"adapter",None) else None
    need(not adapter or adapter.suffix==".gd","expected trusted GDScript adapter")
    jobs = plan(root,args,mid,folder,adapter)
    if args.dry_run:
        return result(dict(game_runs=0,jobs=len(jobs),pack_bytes=(game/PACK).stat().st_size,
                           staged_mod=mid,adapter=bool(adapter),dry_run=True))
    if os.name!="nt":
        return result(issues=[issue("godot.platform",status="inconclusive",expected="Windows")])
    out = inside(root,".modkit/godot")
    start = time.perf_counter()
    pack,created = cached_pack(game,out,args.refresh_pack)
    nonce = secrets.token_hex(16)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        host = Path(tmp)
        bridge = stage(game,pack,host,(mid,folder),adapter,jobs,nonce)
        if inventory:
            save(bridge/"request.json",dict(nonce=nonce,jobs=[],inventory=True,resources=getattr(args,"script",[])))
        staged = time.perf_counter()
        try:
            proc = launch(host,args,mid)
        except subprocess.TimeoutExpired:
            return result(dict(game_runs=1),[issue("godot.timeout",expected=args.timeout,
                status="inconclusive",action="Review cold start cost or increase --timeout")])
        elapsed = round(1000*(time.perf_counter()-staged),2)
        log_file = host/"app.log"
        log = (log_file.read_text(encoding="utf-8",errors="replace") if log_file.exists()
               else (proc.stdout+proc.stderr).decode(errors="replace"))
        errors = diagnostics(log)
        if log_file.exists():
            for line in diagnostics((proc.stdout+proc.stderr).decode(errors="replace")):
                if line not in errors:
                    errors.append(line)
        shutdown,errors = split_shutdown(errors)
        response = inside(bridge,"response.json")
        data = read(response) if response.is_file() else {}
        r = evaluate(jobs,data,nonce,log,mid,getattr(args,"expect",[]),getattr(args,"headless",False))
        m = r["metrics"]
        m.update(game_ms=elapsed,staging_ms=round((staged-start)*1000,2),pack_copied=created,
                 log_bytes=len(log.encode()),errors=len(errors))
        if shutdown:
            r["details"]["shutdown"] = shutdown
            r["issues"].append(issue("godot.shutdown",status="warning",observed=shutdown[0],
                                    action="Compare with godot doctor on the same host"))
        if proc.returncode:
            r["issues"].append(issue("godot.exit",expected=0,observed=proc.returncode,status="inconclusive"))
        if errors:
            r["details"]["runtime_errors"] = errors[:12]
            r["issues"].append(issue("godot.engine",expected=0,observed=errors[0],measurements={"count":len(errors)}))
        for job in jobs:
            if digest(job["source"])!=job["sha"]:
                r["issues"].append(issue("godot.changed",Path(job["source"]).name,status="inconclusive"))
        if inventory and not blocked(r):
            r["details"]["inventory"] = data.get("inventory",{})
        if args.mode=="preview" and not blocked(r):
            image = inside(bridge,"preview.png")
            dimensions = data["jobs"][0].get("image",[])
            header = image.read_bytes()[:24] if image.is_file() else b""
            if (not header.startswith(b"\x89PNG\r\n\x1a\n") or len(header)!=24 or len(dimensions)!=3
                    or dimensions[2]<3 or list(struct.unpack(">II",header[16:24]))!=dimensions[:2]):
                r["issues"].append(issue("godot.capture",status="inconclusive",expected="nonblank PNG"))
            else:
                key = hashlib.sha256(compact(jobs).encode()).hexdigest()[:20]
                target = inside(out,"preview-"+key+".png")
                image.replace(target)
                m.update(preview=str(target),rendered_views=1)
        return r

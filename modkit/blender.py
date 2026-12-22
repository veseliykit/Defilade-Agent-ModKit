"""Declarative jobs for a private, finite Blender background process."""
import hashlib
from pathlib import Path
import subprocess
import tempfile

from .asset import asset, load_glb, profile
from .core import (blocked, compact, digest, finite, inside, issue, linked, need,
                   read, result, save, tool)
from .intelligence import load, source_file
from .project import environment
from .metrics import blender_started, launches

VIEWS = ("hero","front","right","back","left","top","rear")
FIELDS = {"source","other","object","steps","exports","views","frames","size","samples",
          "style","profile","max_change"}
OPS = {
    "rename": ({"name"},set()),
    "duplicate": ({"name"},set()),
    "transform": (set(),{"location","rotation_deg","scale"}),
    "pivot": ({"offset"},set()),
    "attach": ({"base","offset"},{"rotation_deg"}),
    "socket": ({"name","offset"},{"rotation_deg"}),
    "material": (set(),{"slot","color","roughness","metallic"}),
    "decimate": ({"ratio"},set()),
    "append": ({"file","name"},set())
}


def add_commands(sub):
    group = sub.add_parser("blender",help="inspect, edit, export or render private asset copies")
    modes = group.add_subparsers(dest="mode",required=True)
    for mode in ("inspect","preview","compare","apply","batch"):
        cmd = modes.add_parser(mode)
        cmd.add_argument("file",help="job manifest" if mode=="batch" else "GLB, blend or @/indexed/path.glb")
        cmd.add_argument("--fresh",action="store_true",help="bypass result reuse")
        if mode=="apply":
            cmd.add_argument("--recipe",required=True)
        if mode in ("inspect","preview","compare"):
            cmd.add_argument("--object",help="focus on one exact mesh name")
        if mode=="compare":
            cmd.add_argument("other")
            cmd.add_argument("--max-change",type=float,help="maximum changed pixel fraction, 0 to 1")
        if mode in ("preview","compare"):
            cmd.add_argument("--views",default="hero,front,right,top",help="comma-separated "+",".join(VIEWS))
            cmd.add_argument("--frames",default="",help="comma-separated integer frames")
            cmd.add_argument("--size",type=int,default=512,help="square image side in pixels")
            cmd.add_argument("--samples",type=int,default=6)
            cmd.add_argument("--style",choices=("material","clay"),default="material")


def text(value):
    return isinstance(value,str) and value.strip() and len(value.encode())<=63


def vector(v):
    return isinstance(v,list) and len(v)==3 and all(finite(x,-1e6) and x<=1e6 for x in v)


def validate_step(s):
    need(isinstance(s,dict) and s.get("op") in OPS and text(s.get("object")),"unknown operation or missing object")
    required,optional = OPS[s["op"]]
    need(required<=s.keys()<=required|optional|{"object","op"},"missing or unknown operation fields")
    for k in ("name","base"):
        need(k not in s or text(s[k]),"expected short, non-empty object name")
    for k in ("offset","location","scale","rotation_deg","color"):
        need(k not in s or vector(s[k]),"expected numeric XYZ or RGB vector for "+k)
    need(all(x>0 for x in s.get("scale",[])),"scale values must be positive")
    need(all(0<=x<=1 for x in s.get("color",[])),"color uses linear RGB in [0,1]")
    for k in ("ratio","roughness","metallic"):
        need(k not in s or (finite(s[k]) and s[k]<=1),"expected fraction for "+k)
    need(0<s.get("ratio",.5)<1,"decimate ratio must be between zero and one")
    need(type(s.get("slot",0)) is int and s.get("slot",0)>=0,"invalid material slot")
    if s["op"] in ("material","transform"):
        need((optional-{"slot"}) & s.keys(),"empty edit")


def jobs(root,args):
    if args.mode=="batch":
        doc = read(root/args.file)
        need(set(doc)=={"jobs"} and isinstance(doc["jobs"],list) and 1<=len(doc["jobs"])<=64,
             "expected 1 to 64 jobs")
        return doc["jobs"]
    if args.mode=="apply":
        job = read(root/args.recipe)
        need("source" not in job and "other" not in job,"apply selects one source on the command line")
        job.setdefault("exports",["glb"])
        return [dict(job,source=args.file)]
    job = dict(source=args.file,object=args.object)
    if args.mode=="compare":
        job.update(other=args.other,max_change=args.max_change)
    if args.mode!="inspect":
        job.update(views=args.views.split(","),size=args.size,samples=args.samples,style=args.style,
                   frames=[int(f) for f in args.frames.split(",")] if args.frames else [])
    return [job]


def normalize(root,job):
    need(isinstance(job,dict) and set(job)<=FIELDS and "source" in job,"invalid job fields")
    j = dict(object=None,steps=[],views=[],exports=[],profile={},frames=[],size=512,
             samples=6,style="material",max_change=None)
    j.update(job)
    if isinstance(j["profile"],str):
        j["profile"] = read(root/j["profile"])
    profile(j["profile"])
    need(not j["profile"] or "glb" in j["exports"],"validation profiles require GLB export")
    need(j["object"] is None or text(j["object"]),"invalid focus name")
    need(isinstance(j["steps"],list) and len(j["steps"])<=256,"too many edits")
    need(isinstance(j["exports"],list) and len(j["exports"])==len(set(j["exports"])) and
         set(j["exports"])<={"glb","blend"},"unknown export")
    need(not j["steps"] or j["exports"] or j["views"],"edits require an export or preview")
    need(isinstance(j["views"],list) and set(j["views"])<=set(VIEWS)
         and len(set(j["views"]))==len(j["views"]),"unknown or duplicate view")
    need(isinstance(j["frames"],list) and all(type(f) is int and 0<=f<=100000 for f in j["frames"])
         and len(set(j["frames"]))==len(j["frames"]),"invalid frame numbers")
    need(type(j["size"]) is int and 96<=j["size"]<=2048 and type(j["samples"]) is int
         and 1<=j["samples"]<=64 and j["style"] in ("material","clay"),"invalid preview settings")
    need("other" not in j or j["views"] and not j["steps"] and not j["exports"],
         "comparison requires views and two original files")
    need(j["max_change"] is None or ("other" in j and finite(j["max_change"]) and j["max_change"]<=1),
         "expected a comparison threshold in [0,1]")
    count = len(j["views"])*max(1,len(j["frames"]))*(2 if "other" in j else 1)
    need(count<=48 and count*j["size"]**2<=24000000,"split large sheets across jobs")
    files = {}

    def resolve(name,only_glb=False):
        need(isinstance(name,str) and name,"expected input path")
        db = load(root) if name.startswith("@/") else None
        if db:
            need(name[2:] in db["files"],"missing indexed path")
        f = source_file(root,db,name[2:]) if db else root/name
        need(f.is_file() and not linked(f) and f.suffix.lower() in
             ((".glb",) if only_glb else (".blend",".glb")),"expected a regular local model")
        f = f.resolve()
        files[f] = db["files"][name[2:]]["sha"] if db else digest(f)
        if f.suffix.lower()==".glb":
            doc = load_glb(f)
            if j["exports"] or only_glb:
                need(len(doc.get("animations",[]))<=(0 if only_glb else 1),
                     "multiple clips or animated attachment unsupported")
            if only_glb:
                need(not doc.get("skins"),"append supports rigid meshes")
        return str(f)

    for k in ("source","other"):
        if k in j:
            j[k] = resolve(j[k])
    for s in j["steps"]:
        validate_step(s)
        if s["op"]=="append":
            s["file"] = resolve(s["file"],True)
    return j,files


def fingerprint(j,files,version):
    data = compact([j,{str(f):sha for f,sha in files.items()},version])
    return hashlib.sha256(data.encode()).hexdigest()[:32]


def cached(folder):
    receipt = inside(folder,"receipt.json")
    if not receipt.is_file():
        return None
    try:
        doc = read(receipt)
        for name,sha in doc["hashes"].items():
            f = inside(folder,name)
            if f.parent!=folder or not f.is_file() or digest(f)!=sha:
                return None
        r = doc["result"]
        if not blocked(r) and r["metrics"].get("khronos")!="skipped":
            return r
    except (ValueError,TypeError,KeyError,OSError,AttributeError):
        pass
    return None


def verify(j,folder,r):
    candidate = folder/"model.glb"
    checks = asset(candidate,j["profile"])
    m = checks["metrics"]
    r["issues"].extend(checks["issues"])
    r["metrics"]["khronos"] = m.get("khronos")
    r["details"]["validation"] = checks["details"]
    if blocked(checks):
        return
    if r["metrics"]["triangles"]!=m["triangles"]:
        r["issues"].append(issue("export.triangles",expected=r["metrics"]["triangles"],observed=m["triangles"]))
    lost = set(r["details"]["mesh_names"])-set(checks["details"]["objects"].values())
    if lost:
        r["issues"].append(issue("export.mesh_names",observed=sorted(lost)))
    if r["details"]["animation"] and not m["clips"]:
        r["issues"].append(issue("export.lost_clip",expected="animation"))
    if j["source"].lower().endswith(".glb"):
        doc = load_glb(Path(j["source"]))
        out = load_glb(candidate)
        if len(doc.get("skins",[]))!=len(out.get("skins",[])):
            r["issues"].append(issue("export.skins",expected=len(doc.get("skins",[])),
                                     observed=len(out.get("skins",[]))))
        if doc.get("images") and not out.get("images"):
            r["issues"].append(issue("export.images",expected="retained embedded images"))
        for clip in doc.get("animations",[]):
            names = {doc["nodes"][c["target"]["node"]].get("name") for c in clip["channels"]}
            for step in j["steps"]:
                if step["op"]=="rename" and step["object"] in names:
                    names.remove(step["object"])
                    names.add(step["name"])
            lost = names-set(checks["details"]["targets"])
            if lost or not m["clips"]:
                r["issues"].append(issue("export.lost_targets",observed=sorted(map(str,lost))))


def finish(job,temp,folder,data,files):
    if "error" in data:
        return result(issues=[issue("blender.job",Path(job["source"]).name,observed=data["error"],
                                    action="Review the named object, step and recipe")])
    r = result(data["metrics"],details=data["details"])
    if "glb" in job["exports"]:
        verify(job,temp,r)
    if job["max_change"] is not None and r["metrics"]["changed_fraction"]>job["max_change"]:
        r["issues"].append(issue("preview.difference",expected=job["max_change"],
                                 observed=r["metrics"]["changed_fraction"]))
    for row in r["issues"]:
        row["file"] = Path(job["source"]).name
    need(all(digest(f)==sha for f,sha in files.items()),"input changed during Blender operation")
    if blocked(r) and not job.get("other"):
        return r
    artifacts = sorted(p for p in temp.iterdir() if p.suffix in (".png",".glb",".blend"))
    hashes = {p.name:digest(p) for p in artifacts}
    for ext in job["exports"]:
        need("model."+ext in hashes,"missing Blender output")
    if job["views"]:
        need("sheet.png" in hashes,"missing preview sheet")
    folder.mkdir(parents=True,exist_ok=True)
    for p in artifacts:
        need(inside(folder,p.name).resolve() not in files,"refusing to overwrite an input")
    for p in artifacts:
        p.replace(inside(folder,p.name))
    r["metrics"]["output"] = str(folder)
    r["details"]["artifacts"] = hashes
    save(inside(folder,"receipt.json"),dict(hashes=hashes,result=r))
    return r


def process(root,args):
    requests = [normalize(root,j) for j in jobs(root,args)]
    if args.dry_run:
        return result(dict(jobs=len(requests),dry_run=True,blender_runs=0,
                           steps=sum(len(j["steps"]) for j,_ in requests)))
    executable = tool("blender")
    if not executable:
        return result(issues=[issue("tool.blender",status="inconclusive",action="Set MODKIT_BLENDER")])
    version = [digest(Path(__file__).with_name(k)) for k in ("blender.py","scene_ops.py","worker.py","asset.py","core.py")]
    stat = Path(executable).stat()
    version.extend((executable,stat.st_size,stat.st_mtime_ns))
    if any("glb" in j["exports"] for j,_ in requests):
        version.append(environment())
    output = inside(root,".modkit/blender")
    output.mkdir(parents=True,exist_ok=True)
    records, queue, folders = {}, {}, {}
    initial_runs = launches()
    hits = views = 0
    saved = 0.0
    with tempfile.TemporaryDirectory(dir=output) as scratch:
        scratch = Path(scratch)
        for i,(job,files) in enumerate(requests):
            key = fingerprint(job,files,version)
            folder = inside(output,key)
            need(folder not in folders.values(),"duplicate batch job")
            folders[i] = folder
            reusable = not args.fresh and all(p.suffix.lower()==".glb" for p in files)
            hit = cached(folder) if reusable else None
            if hit:
                records[i] = hit
                hit["metrics"]["prior_work_ms"] = hit["metrics"].pop("work_ms")
                saved += hit["metrics"]["prior_work_ms"]
                hits += 1
            else:
                work = scratch/str(i)
                work.mkdir()
                queue[i] = dict(job,folder=str(work))
        if queue:
            request = scratch/"request.json"
            save(request,{"jobs":list(queue.values())})
            blender_started()
            proc = subprocess.run([executable,"--background","--factory-startup","--disable-autoexec",
                                   "--python-exit-code","7","--python",str(Path(__file__).with_name("scene_ops.py")),
                                   "--",str(request)],cwd=scratch,capture_output=True,timeout=300+120*len(queue))

            for i,item in queue.items():
                tmp = Path(item["folder"])
                response = tmp/"result.json"
                if not response.is_file():
                    records[i] = result(issues=[issue("blender.execution",observed=proc.returncode,
                                  status="inconclusive",action="Inspect local report for process diagnostics")],
                                  details={"diagnostic":(proc.stdout+proc.stderr)[-1800:].decode(errors="replace")})
                    continue
                j,files = requests[i]
                data = read(response)
                r = finish(j,tmp,folders[i],data,files)
                views += r["metrics"].get("views",0)
                records[i] = r
    rows = [records[i] for i in range(len(requests))]
    stats = dict(jobs=len(rows),processed=len(queue),reused=hits,blender_runs=launches()-initial_runs,
                 rendered_views=views,cached_work_ms=round(saved,3))
    if len(rows)==1:
        rows[0]["metrics"].update(stats)
        return rows[0]
    stats["outputs"] = [r["metrics"]["output"] for r in rows if "output" in r["metrics"]][:4]
    stats["failed_jobs"] = sum(blocked(r) for r in rows)
    return result(stats,[a for r in rows for a in r["issues"]],{"jobs":rows})

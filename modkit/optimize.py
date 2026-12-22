"""Static resource budgets, validated Blender LODs and private engine trials."""
import hashlib
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace
from . import blender, godot, live
from .core import inside, need, read, save, result, issue, digest, blocked, compact, finite, atomic
from .asset import load_glb, asset, at
from .perf import summarize, compare


def add_commands(sub):
    ops=sub.add_parser("optimize").add_subparsers(dest="mode",required=True)
    for op in ("audit","lod","trial"):
        cmd=ops.add_parser(op)
        cmd.add_argument("file",help="self-contained GLB or indexed @/ file")
        if op=="audit":
            cmd.add_argument("--copies",type=int,default=1)
            cmd.add_argument("--budget",type=int,help="total triangle limit")
        if op=="lod":
            cmd.add_argument("--objects",help="comma-separated mesh node names, default all large rigid meshes")
            cmd.add_argument("--ratios",default="0.60,0.30")
            cmd.add_argument("--distances",default="30,65")
            cmd.add_argument("--minimum",type=int,default=250)
            cmd.add_argument("--fresh",action="store_true")
        if op=="trial":
            cmd.add_argument("--lod",help="validated lod.json from optimize lod")
            cmd.add_argument("--copies",type=int,default=36)
            cmd.add_argument("--centered",action="store_true",help="center one cell at the origin")
            cmd.add_argument("--cell",type=float,default=32)
            cmd.add_argument("--frames",type=int,default=120)
            cmd.add_argument("--rounds",type=int,default=3)
            cmd.add_argument("--warmup",type=int,default=45)
            cmd.add_argument("--timeout",type=int,default=150)
            cmd.add_argument("--name",default="trial")
            cmd.add_argument("--max-change",type=float,default=1.0)


def census(doc):
    rows=[]
    for n in doc["nodes"]:
        if "mesh" not in n:continue
        mesh=at(doc["meshes"],n["mesh"])
        total=0
        for p in mesh["primitives"]:
            need(p.get("mode",4)==4,"only triangle lists are supported")
            idx=p["indices"] if "indices" in p else p["attributes"]["POSITION"]
            count=at(doc["accessors"],idx)["count"]
            need(count>0 and count%3==0,"invalid triangle stream")
            total+=count//3
        rows.append(dict(name=n.get("name",""),triangles=total,mesh=n["mesh"],surfaces=len(mesh["primitives"])))
    need(rows,"no mesh instances")
    return sorted(rows,key=lambda r:-r["triangles"])


def guard(doc):
    need(not doc.get("skins") and not doc.get("animations") and not doc.get("cameras")
         and not any("skin" in n for n in doc["nodes"])
         and not any(p.get("targets") for m in doc["meshes"] for p in m["primitives"]),
         "static rigid props only, animated, skinned or morph targets require author review")
    need(not any(m.get("alphaMode")=="BLEND" for m in doc.get("materials",[])),
         "transparent materials require sorting review")
    need(len(doc.get("scenes",[]))==1 and not doc.get("extensionsRequired"),
         "expected a single plain GLB scene")


def levels(args,rows):
    ratios=[float(x) for x in args.ratios.split(",")]
    distances=[float(x) for x in args.distances.split(",")]
    need(1<=len(ratios)<=4 and len(ratios)==len(distances) and
         all(finite(x) and 0<x<1 for x in ratios) and all(finite(d) and 0<d<=100000 for d in distances)
         and all(a>b for a,b in zip(ratios,ratios[1:])) and all(a<b for a,b in zip(distances,distances[1:])),
         "use one to four decreasing ratios and matching increasing distances")
    names=[r["name"] for r in rows]
    need(len(names)==len(set(names)) and all(names),"unique named mesh nodes required")
    need(args.minimum>0,"minimum must be positive")
    selected=args.objects.split(",") if args.objects else [r["name"] for r in rows if r["triangles"]>=args.minimum]
    need(selected and len(set(selected))==len(selected) and set(selected)<=set(names),"missing or duplicate mesh selection")
    return selected,ratios,distances


def lod(root,args,path,rows):
    names,ratios,distances=levels(args,rows)
    original=digest(path)
    jobs=[dict(source=args.file,exports=["glb"],profile={"required":[n["name"] for n in rows]},
               steps=[dict(op="decimate",object=n,ratio=r) for n in names]) for r in ratios]
    if args.dry_run:return result(dict(levels=len(jobs),meshes=len(names),blender_runs=0))
    out=inside(root,".modkit/optimization")
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        job=Path(temp)/"jobs.json"
        save(job,dict(jobs=jobs))
        data=blender.process(root,SimpleNamespace(mode="batch",file=job.absolute(),fresh=args.fresh,dry_run=False))
    if blocked(data):return data
    entries=data["details"].get("jobs",[data])
    need(len(entries)==len(ratios) and digest(path)==original,"incomplete levels or source changed")
    last=sum(r["triangles"] for r in rows)
    manifest=dict(source=original,triangles=last,levels=[],objects=names)
    sources=[]
    for i,r in enumerate(entries):
        f=Path(r["metrics"]["output"])/"model.glb"
        count=sum(row["triangles"] for row in census(load_glb(f)))
        need(0<count<last and digest(f)==r["details"]["artifacts"]["model.glb"],"each output must reduce triangles")
        last=count
        manifest["levels"].append(dict(file=f"lod{i+1}.glb",sha=digest(f),triangles=count,
                                        distance=distances[i],ratio=ratios[i]))
        sources.append(f)
    key=hashlib.sha256(compact(manifest).encode()).hexdigest()[:20]
    dest=inside(out,key)
    for row,f in zip(manifest["levels"],sources):
        target=inside(dest,row["file"])
        need(target.resolve()!=path,"input collision")
        atomic(target,f.read_bytes())
        need(digest(target)==row["sha"],"LOD changed during copy")
    save(inside(dest,"lod.json"),manifest)
    return result(dict(levels=len(entries),triangles=[manifest["triangles"]]+[r["triangles"] for r in manifest["levels"]],
            processed=data["metrics"]["processed"],reused=data["metrics"]["reused"],blender_runs=data["metrics"]["blender_runs"],
            output=str(dest/"lod.json")),data["issues"],manifest)


def trial(root,args,path,triangles):
    name=live.label(args.name)
    need(1<=args.copies<=512 and args.copies*triangles<=8000000 and finite(args.cell) and 0<args.cell<=10000,
         "use 1-512 copies, at most eight million triangles and positive cell size")
    need(30<=args.frames<=2000 and 5<=args.warmup<=500 and 1<=args.rounds<=8 and
         5<=args.timeout<=600 and finite(args.max_change) and args.max_change<=1,"invalid trial limits")
    sources=[(path,digest(path))]
    distances=[]
    if args.lod:
        f=godot.resolve(root,args.lod)
        config=read(f)
        need(config["source"]==sources[0][1] and 1<=len(config["levels"])<=4,"LOD source mismatch")
        for i,row in enumerate(config["levels"]):
            mesh=inside(f.parent,row["file"])
            need(row["file"]==f"lod{i+1}.glb" and digest(mesh)==row["sha"],"invalid LOD output")
            guard(load_glb(mesh))
            need(finite(row["distance"]) and row["distance"]>(distances[-1] if distances else 0),"invalid distance")
            distances.append(row["distance"])
            sources.append((mesh,row["sha"]))
    settings=dict(scope="model",frames=args.frames,warmup=args.warmup,rounds=args.rounds)
    params=dict(hashes=[sha for _,sha in sources],distances=distances,copies=args.copies,
                cell=args.cell,centered=args.centered,sample=settings)
    if args.dry_run:return result(dict(dry_run=True,**params))
    out=inside(root,".modkit/godot/live")
    state=inside(out,"session.json")
    need(state.is_file(),"start a private session first")
    with live.lock(out):
        st=read(state)
        host,b=live.locate(out,st)
        need(not st["model"] and (b/"optimize.gd").is_file(),"start a 0.7 session with no preview model")
        for src,sha in sources:
            target=inside(b,sha+".glb")
            if not target.exists():shutil.copyfile(src,target)
            need(digest(target)==sha,"trial input changed")
        data=live.send(host,b,st,state,"trial",params,args.timeout)
        need(not live.errors(host),"engine errors during trial")
        a,c=[summarize(data[k],settings,st) for k in ("plain","optimized")]
        r=compare(a,c)
        if blocked(r):return r
        before=data["plain_stats"]
        after=data["optimized_stats"]
        need(before["instances"]==after["instances"]==args.copies and after["groups"]>0,
             "missing instances or batches")
        r["details"].update(trial=data,params=params)
        m=r["metrics"]
        m.update(instances=args.copies,batches=after["groups"],levels=after["levels"],changed_fraction=data["changed"],
                 cache_hits=data["cache_hits"],samples=2*args.frames*args.rounds,rendered_views=2)
        for k in ("viewport_gpu_ms","viewport_cpu_ms"):
            m[k]=r["details"]["metrics"][k]
        if m["draw_calls"]["delta"]>0:
            r["issues"].append(issue("optimize.draws",status="warning",observed=m["draw_calls"]["delta"],
                 action="More draws than the engine baseline. Try a larger cell and check culling."))
        if data["changed"]>args.max_change:
            r["issues"].append(issue("optimize.visual",expected=args.max_change,observed=data["changed"]))
        for role in ("plain","optimized"):
            raw=inside(b,role+".png").read_bytes()
            need(raw.startswith(b"\x89PNG\r\n\x1a\n"),"missing trial capture")
            atomic(inside(out,name+"-"+role+".png"),raw)
        return r


def process(root,args):
    path=godot.resolve(root,args.file)
    doc=load_glb(path)
    rows=census(doc)
    triangles=sum(r["triangles"] for r in rows)
    if args.mode=="audit":
        need(1<=args.copies<=1000000 and (args.budget is None or args.budget>0),"invalid budget")
        m=dict(triangles=triangles,total=triangles*args.copies,mesh_nodes=len(rows),
               unique_meshes=len({r["mesh"] for r in rows}),materials=len(doc.get("materials",[])),
               surfaces=sum(r["surfaces"] for r in rows),images=len(doc.get("images",[])),
               bytes=path.stat().st_size,heaviest=rows[:3])
        try:guard(doc)
        except ValueError as e:m["static_blocker"]=str(e)
        issues=[issue("optimize.budget",expected=args.budget,observed=m["total"])] if args.budget and m["total"]>args.budget else []
        return result(m,issues,dict(nodes=rows))
    guard(doc)
    need(not blocked(asset(path,{},check=False)),"invalid GLB")
    if args.mode=="lod":return lod(root,args,path,rows)
    return trial(root,args,path,triangles)

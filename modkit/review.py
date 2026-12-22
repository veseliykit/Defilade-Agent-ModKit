"""Run a fixed set of read and validation operations with a single agent response."""
import re
import subprocess
import time
from .core import inside, issue, need, read, result, digest

SAFE = {
    ("project","inspect"): set(),
    ("project","validate"): {"--changed-only"},
    ("asset","inspect"): {"--profile"},
    ("asset","validate"): {"--profile"},
    ("animation","inspect"): {"--profile"},
    ("animation","validate"): {"--profile"},
    ("optimize","audit"): {"--copies","--budget"},
    ("voice","check"): set(),
    ("engine","inspect"): set(),
    ("compatibility","report"): set(),
    ("context","changes"): set(),
}


def add_commands(sub):
    ops=sub.add_parser("review",help="run several checks with one short response").add_subparsers(dest="mode",required=True)
    for mode in ("plan","run"):
        cmd=ops.add_parser(mode)
        cmd.add_argument("file",help="workspace-relative JSON check list")
        cmd.add_argument("--fresh",action="store_true",help="ignore past receipts and project check results")
        if mode=="run":
            cmd.add_argument("--focus",help="also return project consumers of this file")
    ops.add_parser("show").add_argument("key",help="one item in the last review")


def check_input(root,name):
    path=inside(root,name)
    need(not name.casefold().startswith(".modkit/reviews/"),"reserved receipt path")
    need(name.casefold() not in (".modkit/reports/review-plan.json",".modkit/reports/review-run.json",".modkit/reports/review-show.json"),
         "review output collision")
    return path


def plan(root,doc):
    from .cli import parse
    need(set(doc)=={"checks"} and isinstance(doc["checks"],dict) and 1<=len(doc["checks"])<=32,
         "expected a checks object with 1 to 32 entries")
    specs={}
    for key,argv in doc["checks"].items():
        need(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}",key) and isinstance(argv,list)
             and 2<=len(argv)<=64 and all(isinstance(s,str) and 0<len(s)<=512 for s in argv),
             "expected a short check name and argument list")
        pair=tuple(argv[:2])
        need(pair in SAFE and all(not x.startswith("-") or x in SAFE[pair] for x in argv[2:]),
             "unsupported operation or flag in "+key)
        if pair==("context","changes"):need(len(argv)==2,"expected context changes")
        job=parse(argv)
        job.root=root
        job.no_measure=True
        for field in ("file","profile"):
            value=getattr(job,field,None)
            if value:
                name=str(value).replace("\\","/")
                if name.startswith("@/"):
                    need(field=="file" and pair==("optimize","audit"),"indexed inputs support optimize audit")
                    name=name[2:]
                check_input(root,name)
        specs[key]=(tuple(argv),job)
    return specs


def process(root,args):
    from .cli import execute
    if args.mode=="show":
        report=read(inside(root,".modkit/reports/review-run.json"))
        need(report.get("command")=="review run" and args.key in report["details"].get("checks",{}),
             "no such check in the saved review")
        history=report["details"]
        manifest=check_input(root,history["manifest"])
        need(manifest.is_file() and digest(manifest)==history["definition"],"review definition changed, rerun it")
        r=history["checks"][args.key]
        return result(dict(r["metrics"],saved=True,key=args.key),r["issues"],r["details"])
    source=check_input(root,str(args.file).replace("\\","/"))
    need(source.is_file(),"missing review definition")
    signature=digest(source)
    specs=plan(root,read(source))
    focus=getattr(args,"focus",None)
    if focus:
        check_input(root,focus)
        need(any(j.family=="project" for _,j in specs.values()),"--focus requires a project check")
    if args.dry_run:return result(dict(checks=len(specs),dry_run=True))
    from .receipts import Receipts
    from .impact import summary, project_focus
    receipts=Receipts(root,source,getattr(args,"fresh",False))
    cache,rows,issues,timings={},{},[],{}
    affected, hits, scheduled, changes=[],[],[],{}
    for key,(identity,job) in specs.items():
        started=time.perf_counter()
        if identity not in cache:
            token=receipts.key(identity,job)
            saved=receipts.lookup(token)
            if saved is not None:
                hits.append(key)
            else:
                scheduled.append(key)
            if args.mode=="plan":
                cache[identity]=None
                continue
            if saved is not None:
                row=saved
            else:
                if job.family=="project" and getattr(args,"fresh",False):
                    job.changed_only=False
                try:
                    row=execute(job)
                except (OSError,RuntimeError,subprocess.SubprocessError) as e:
                    row=result(issues=[issue("review.unavailable",status="inconclusive",observed=type(e).__name__)])
                except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError) as e:
                    row=result(issues=[issue("review.input",observed=str(e)[:160])])
            if saved is None and token and not row["issues"] and token!=receipts.key(identity,job,True):
                row=result(issues=[issue("review.changed",status="inconclusive",action="Rerun on stable inputs")])
            receipts.remember(token,row)
            cache[identity]=row
        if args.mode=="plan":
            continue
        r=cache[identity]
        rows[key]=r
        if job.family=="project" and "impact" in r["details"]:
            receipts.observe_project(r["details"])
            if focus:
                try:
                    info=project_focus(r["details"],focus.removeprefix(r["details"]["mod"]+"/"))
                    r["details"]["focus"]=info
                    changes=dict(total=len(info["affected"]),**summary(info))
                except ValueError as e:
                    r["issues"].append(issue("review.focus",observed=str(e)))
            elif not changes:
                changes=summary(r["details"]["impact"])
        timings[key]=round((time.perf_counter()-started)*1000,3)
        if r["issues"]:
            affected.append(key)
            for x in r["issues"]:
                issues.append(dict(x,measurements={**x.get("measurements",{}),"check":key}))
    need(digest(source)==signature,"review definition changed while running")
    if args.mode=="plan":
        return result(dict(checks=len(specs),run=len(scheduled),cached=len(hits),next=scheduled[:6]),
                      details=dict(run=scheduled,cached=hits))
    receipts.commit()
    counts=dict(checks=len(rows),processed=len(scheduled),reused=len(rows)-len(scheduled),
                cached=len(hits),passed=len(rows)-len(affected),attention=affected[:4])
    if changes:
        counts["impact"]=changes
    return result(counts,issues,dict(checks=rows,elapsed_ms=timings,definition=signature,
                                     cached=hits,executed=scheduled,manifest=source.relative_to(root).as_posix()))

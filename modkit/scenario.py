"""Declarative checks. Only the explicitly trusted adapter supplies game actions."""
import os
import re
import time
from pathlib import Path

from . import live
from .core import compact, digest, inside, issue, need, read, result

NAME = r"[A-Za-z_][A-Za-z0-9_-]{0,62}"


def add_commands(sub):
    modes=sub.add_parser("scenario",help="run offline game checks through a trusted adapter").add_subparsers(dest="mode",required=True)
    for mode in ("plan","run","replay"):
        p=modes.add_parser(mode)
        p.add_argument("file",type=Path)
        p.add_argument("--changed",action="append",help="index-relative changed path for a suite")
        p.add_argument("--indexed-changes",action="store_true",help="select suite cases from the latest index delta")
        if mode=="replay":
            p.add_argument("--from-report",required=True)
        if mode=="run":
            p.add_argument("--game",type=Path)
            p.add_argument("--mod",required=True)
            p.add_argument("--adapter",required=True)
            p.add_argument("--audio", action="store_true", help="use system audio for sound checks")
            p.add_argument("--timeout",type=int,default=200)
            p.set_defaults(expect=[],self_test=False,idle=120,refresh_pack=False)


def number(n):
    return type(n) in (float,int) and abs(n)<=2**53


def validate(spec):
    need(set(spec)=={"name","steps"} and re.fullmatch(NAME,spec["name"]),"invalid scenario name or fields")
    steps=spec["steps"]
    need(isinstance(steps,list) and 1<=len(steps)<=64,"expected 1..64 steps")
    seen=set()
    for s in steps:
        need(isinstance(s,dict) and set(s)<={"id","action","params","frames","expect"},"unknown step fields")
        need(re.fullmatch(NAME,s["id"]) and s["id"] not in seen,"invalid or duplicate step")
        seen.add(s["id"])
        if "action" in s:
            need(re.fullmatch(NAME,s["action"]),"invalid action")
        need(isinstance(s.get("params",{}),dict) and ("params" not in s or "action" in s),"params require an action")
        frames=s.get("frames",0)
        need(type(frames) is int and 0<=frames<=7200,"invalid physics frame count")
        checks=s["expect"]
        need(isinstance(checks,dict) and 1<=len(checks)<=64,"every step needs 1..64 assertions")
        for path,want in checks.items():
            need(all(re.fullmatch(NAME,key) for key in path.split(".")),"invalid observation path")
            if isinstance(want,dict):
                need(want and set(want)<={"min","max"} and all(number(v) for v in want.values())
                     and want.get("min",-2**53)<=want.get("max",2**53),"invalid inclusive bounds")
            else:
                need(type(want) in (str,bool) or number(want),"expected scalar or min/max")
    need(len(compact(spec).encode())<=65536,"scenario too large")


def compare(spec, rows):
    issues=[]
    count=0
    need(isinstance(rows,list) and len(rows)==len(spec["steps"]),"incomplete step evidence")
    for s,row in zip(spec["steps"],rows):
        need(row["id"]==s["id"],"step order mismatch")
        data=row["data"]
        if data.get("match") is not True or data.get("ok") is not True:
            issues.append(issue("scenario.unverified",obj=s["id"],status="inconclusive"))
            continue
        for path,want in s["expect"].items():
            count+=1
            value=data
            for key in path.split("."):
                value=value.get(key) if isinstance(value,dict) else None
            if value is None:
                issues.append(issue("scenario.missing",obj=s["id"]+"."+path,status="inconclusive"))
                continue
            if isinstance(want,dict):
                ok=number(value) and want.get("min",-2**53)<=value<=want.get("max",2**53)
            else:
                ok=value==want and (type(value)==type(want) or number(want) and number(value))
            if not ok:
                issues.append(issue("scenario.mismatch",obj=s["id"]+"."+path,expected=want,observed=value))
    return count,issues


def compile_plan(root, path, args):
    source = read(path)
    changed = set(getattr(args,"changed",None) or [])
    indexed = getattr(args,"indexed_changes",False)
    cases = source.get("cases")
    if cases is None:
        need(not changed and not indexed,"filtering requires a suite")
        entries=[source]
    else:
        need(set(source)=={"name","cases"} and isinstance(cases,list) and 1<=len(cases)<=64,
             "expected 1..64 scenario file paths")
        need(all(isinstance(f,str) and f.endswith(".json") for f in cases)
             and len(set(cases))==len(cases),"invalid or duplicate case")
        if changed or indexed:
            from .intelligence import INDEX, expand
            db=read(inside(root,INDEX))
            if indexed:
                for k in ("added","modified","removed","affected"):
                    changed.update(db["changes"].get(k,[]))
            need(changed<=set(db["files"])|set(db["changes"].get("removed",[])),
                 "unknown changed file, use index-relative paths")
            affected=changed | set(expand(db["edges"],changed,True))
            tests={t for card in db["components"].values() if affected.intersection(card["files"])
                   for t in card.get("tests",[])}
            cases=[f for f in cases if f in tests]
            need(cases,"no related cases selected, check the index and component bindings")
        entries=[]
        for file in cases:
            f=inside(root,file)
            need(f.stat().st_size<=262144,"scenario input exceeds 256 KiB")
            entries.append(read(f))
    steps=[]
    for item in entries:
        need(set(item)=={"name","steps"} and isinstance(item["name"],str) and re.fullmatch(NAME,item["name"])
             and isinstance(item["steps"],list) and item["steps"],"invalid scenario or nested suite")
        for raw in item["steps"]:
            need(isinstance(raw,dict) and isinstance(raw.get("id"),str),"expected named step")
            step=raw.copy()
            if cases is not None:step["id"]=item["name"]+"_"+step["id"]
            if "do" in step:
                ops=step.pop("do")
                need("params" not in step and "action" not in step and isinstance(ops,list)
                     and 1<=len(ops)<=64,"expected 1..64 operations without action or params")
                for op in ops:
                    need(isinstance(op,dict) and len(op)==1 and re.fullmatch(NAME,next(iter(op)))
                         and isinstance(next(iter(op.values())),dict),"invalid operation")
                    if "wait" in op:
                        w=op["wait"]
                        need(set(w)<={"frames","until"} and type(w.get("frames")) is int and
                             1<=w["frames"]<=7200 and ("until" not in w or isinstance(w["until"],str)
                             and re.fullmatch(NAME,w["until"])),"invalid wait")
                step.update(action="sequence",params={"ops":ops})
            steps.append(step)
    spec={"name":source["name"],"steps":steps}
    validate(spec)
    return spec,cases


def close_session(host, bridge, st, state, timeout, issues, proc=None):
    # Only the handle returned by our own launch can prove a dead host.
    # Do not tag an abnormal shutdown as clean or allow pruning its evidence.
    if proc is not None and proc.poll() is not None:
        issues.append(issue("scenario.shutdown",status="inconclusive",observed="host exited: %s"%proc.returncode))
        st["expires"]=time.time()
        live.save(state,st)
        return
    # A missing stop acknowledgement must not discard already verified steps.
    try:
        live.send(host,bridge,st,state,"stop",{},min(timeout,30))
        live.wait(inside(bridge,"ended.json"),host,10)
    except (RuntimeError, ValueError, OSError) as exc:
        issues.append(issue("scenario.shutdown",status="inconclusive",observed=str(exc)[:160]))


def process(root,args):
    path=inside(root,args.file.as_posix())
    need(path.stat().st_size<=262144,"scenario input exceeds 256 KiB")
    spec,cases=compile_plan(root,path,args)
    metrics=dict(name=spec["name"],steps=len(spec["steps"]),game_runs=0,
                 planned=sum(len(s["expect"]) for s in spec["steps"]))
    if cases is not None:metrics["cases"]=cases
    if args.mode=="plan":
        return result(dict(metrics,plan_only=True))
    if args.mode=="replay":
        saved=read(inside(root,args.from_report))
        need(saved["command"]=="scenario run" and saved["metrics"]["game_runs"]==1,
             "expected a stored game run")
        details=saved["details"]
        need(compact(details["sequence"])==compact(sequence(spec)),"actions or timing changed; rerun the match")
        count,issues=compare(spec,details["rows"])
        return result(dict(metrics,replay=True,checked=count,original=saved["status"]),issues)

    need(15<=args.timeout<=600,"timeout out of range")
    out=inside(root,".modkit/godot/live")
    state=inside(out,"session.json")
    if args.dry_run:
        trial=live.start(root,args,out,state)
        return result(dict(metrics,**{k:v for k,v in trial["metrics"].items() if k!="game_runs"},dry_run=True))
    need(os.name=="nt","live scenarios require Windows")
    out.mkdir(exist_ok=True,parents=True)
    rows=[]
    issues=[]
    begin=time.monotonic()
    with live.lock(out):
        started=[]
        launch=live.start(root,args,out,state,started)
        proc=started[0]
        metrics.update(launch["metrics"])
        st=read(state)
        host,bridge=live.locate(out,st)
        try:
            if not metrics["match"]:
                raise RuntimeError("adapter did not enter an offline match")
            for step in spec["steps"]:
                params={k:step[k] for k in ("action","params","frames") if k in step}
                data=live.send(host,bridge,st,state,"scenario_step",params,args.timeout,proc)
                rows.append(dict(id=step["id"],data=data))
                if not data.get("ok") or not data.get("match"):break
        except RuntimeError as err:
            issues.append(issue("scenario.interrupted",status="inconclusive",observed=str(err)[:160]))
        finally:
            close_session(host,bridge,st,state,args.timeout,issues,proc)
        faults=live.errors(host)
        if faults:issues.append(issue("scenario.engine",observed=faults[0][:180]))
    metrics["game_ms"]=round((time.monotonic()-begin)*1000,1)
    if len(rows)==len(spec["steps"]):
        metrics["checked"],checks=compare(spec,rows)
        issues.extend(checks)
    else:
        issues.append(issue("scenario.incomplete",status="inconclusive",observed=len(rows)))
    return result(metrics,issues,dict(rows=rows,sequence=sequence(spec),adapter=st["fixture"],source=digest(path)))


def sequence(spec):
    return [{k:v for k,v in s.items() if k!="expect"} for s in spec["steps"]]

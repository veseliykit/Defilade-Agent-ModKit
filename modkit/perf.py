"""Paired render measurements. Never combine unrelated loads or frame definitions."""
from collections import Counter
import math
from statistics import median, mean
from .core import compact, need, finite, result, issue

def pct(values,q):
    return sorted(values)[math.ceil(len(values)*q)-1]

def stats(us):
    need(us and all(type(u) is int and u>0 for u in us),"missing frame intervals")
    avg=mean(us)
    return dict(mean_ms=avg/1000,median_ms=median(us)/1000,p95_ms=pct(us,.95)/1000,
                p99_ms=pct(us,.99)/1000,fps=1e6/avg)

def summarize(raw,params,st):
    batches=raw["batches"]
    need(len(batches)==params["rounds"] and raw["method"]=="forced-draw-v1","incomplete render series")
    env=batches[0]["start"]["conditions"]
    need(env["scope"]==params["scope"] and env["camera"] and all(v>0 for v in env["size"]),"missing view")
    meta={k:st[k] for k in ("engine","game","bridge","fixture","sdk","hardware")}
    meta.update(protocol=raw["method"],sync=raw["sync"],settings=params,conditions=env)
    rows=[]
    for b in batches:
        for sample in (b["start"],b["end"]):
            need(compact(sample["conditions"])==compact(env),"scene conditions changed during measurement")
            if st["fixture"] and env["scope"]=="game":
                need(sample["proof"].get("ok") is True and env["match"] and env.get("fixture"),
                     "unverified game fixture")
        need(len(b["us"])==params["frames"] and b["counters"],"incomplete frame sample")
        row=stats(b["us"])
        for k in b["counters"][0]:
            values=[c[k] for c in b["counters"]]
            need(all(finite(x) for x in values),"invalid count")
            row[k]=median(values)
        need(row["draw_calls"] and row["primitives"] and row["rendered"],"no rendered scene measured")
        rows.append(row)
    summary={k:round(median(r[k] for r in rows),4) for k in rows[0]}
    return dict(protocol=meta,mod=st.get("mod"),model=st.get("model"),summary=summary,
                rounds=rows,raw=raw)

def compare(a,b):
    if compact(a["protocol"])!=compact(b["protocol"]):
        keys=set(a["protocol"])|set(b["protocol"])
        return result(issues=[issue("benchmark.mismatch",observed=sorted(k for k in keys
            if compact(a["protocol"].get(k))!=compact(b["protocol"].get(k))),status="inconclusive",
            action="Restore identical fixture, camera, host and frame settings")])
    data={}
    for k,x in a["summary"].items():
        y=b["summary"][k]
        data[k]={"baseline":x,"candidate":y,"delta":round(y-x,4),
            "percent":round(100*(y-x)/x,2) if x else None}
    m={k:data[k] for k in ("mean_ms","p95_ms","p99_ms","fps","draw_calls","primitives")}
    return result(m,details=dict(metrics=data,protocol=a["protocol"],baseline=a["rounds"],candidate=b["rounds"]))

def analyze(data):
    counts=Counter(r[1] for r in data["events"])
    return result({"events":sum(counts.values()),"by_type":dict(counts),"dropped":data["dropped"],
                   "elapsed_ms":round(data["elapsed_us"]/1000,2)},
                   [issue("trace.truncated",status="warning",observed=data["dropped"])] if data["dropped"] else [],
                   data)

def diff(a,b):
    need(a["scope"]==b["scope"],"different snapshot scopes")
    left,right=({n["path"]:n for n in d["tree"]} for d in (a,b))
    changes=dict(added=sorted(right.keys()-left.keys()),removed=sorted(left.keys()-right.keys()),
            changed=sorted(k for k in left.keys() & right.keys() if left[k]!=right[k]))
    return result({k:len(v) for k,v in changes.items()},
        [issue("snapshot.partial",status="warning")] if a["truncated"] or b["truncated"] else [],changes)

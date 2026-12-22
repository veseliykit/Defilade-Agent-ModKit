"""Transitive impact from the union of previous and current reference graphs."""
from collections import defaultdict, deque
from hashlib import sha256
from .core import compact, decode


def fingerprint(value):
    return sha256(compact(value).encode()).hexdigest()


def snapshot(cfg, graph, names):
    profiles = cfg.get("profiles", {})
    effective = {}
    for name in names:
        if name.lower().endswith(".glb"):
            label = cfg.get("assets", {}).get(name, "default")
            effective[name] = [label, fingerprint(profiles.get(label, {}))]
    return dict(mod=cfg["mod"], profiles=effective, dependencies=graph,
                generated=cfg.get("generated", {}), units=cfg.get("units", {}),
                factions=cfg.get("factions", {}))


def seal(key, data):
    # JSON object keys become strings on disk. Normalize before ordering fields.
    return fingerprint([key,decode(compact(data))])


def project_focus(detail, selected):
    paths = detail["hashes"]
    outputs = {k for k, refs in detail["generated"].items() if selected in refs}
    if selected in paths:
        outputs.add(selected)
    if not outputs:
        raise ValueError("select a payload file or a declared authoring input")
    affected = closure(outputs, detail["dependencies"])
    units = {u for u, refs in detail["units"].items() if affected.intersection(refs)}
    factions = {f for f, refs in detail["factions"].items() if units.intersection(refs)}
    return dict(affected=sorted(affected), units=sorted(units), factions=sorted(factions),
                sources=sorted({s for n in outputs for s in detail["generated"].get(n,[])}),
                stale=sorted(affected.intersection(detail["impact"]["stale"])))


def changed(a, b):
    return {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)}


def closure(seeds, *graphs):
    reverse = defaultdict(set)
    for graph in graphs:
        for consumer, inputs in graph.items():
            for source in inputs:
                reverse[source].add(consumer)
    seen = set(seeds)
    queue = deque(sorted(seen))
    while queue:
        for consumer in reverse[queue.popleft()]:
            if consumer not in seen:
                queue.append(consumer)
                seen.add(consumer)
    return seen


def consumers(refs, old, new):
    selected = changed(old, new)
    for graph in (old, new):
        selected.update(k for k, values in graph.items() if refs.intersection(values))
    return selected


def analyze(old, current, hashes, sources, delta, stale):
    before = old.get("graph", {})
    initial = not before or before.get("mod") != current["mod"]
    previous = old.get("hashes", {})
    def diff(key):
        return changed(before.get(key, {}), current[key])
    source_changes = changed(old.get("sources", {}), sources)
    rebuilt = consumers(source_changes, before.get("generated", {}), current["generated"])
    seeds = set(delta) | diff("dependencies") | diff("profiles") | rebuilt
    if initial:
        seeds.update(hashes)
    affected = closure(seeds, before.get("dependencies", {}), current["dependencies"])
    units = consumers(affected, before.get("units", {}), current["units"])
    factions = consumers(units, before.get("factions", {}), current["factions"])
    return dict(initial=initial, added=sorted(hashes.keys()-previous.keys()),
                removed=sorted(previous.keys()-hashes.keys()),
                modified=sorted(changed(previous,hashes) & previous.keys() & hashes.keys()),
                sources=sorted(source_changes), generated=sorted(rebuilt), stale=sorted(stale),
                profiles=sorted(diff("profiles")), edges=sorted(diff("dependencies")),
                affected=sorted(affected), units=sorted(units), factions=sorted(factions))


def summary(impact):
    return {k:impact[k][:5] for k in ("affected","units","factions","sources","stale") if impact[k]}

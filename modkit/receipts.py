"""Workspace-local receipts for deterministic review operations."""
from pathlib import Path
import sys
import subprocess
from . import project
from .core import inside, digest, read, save
from .impact import fingerprint, seal
from .godot import resolve


def files_for(root, path, job, observed):
    """Only dependencies of this model flow into its key, never its consumers."""
    inputs = {"file": str(path)}
    config = inside(root, "modkit.json")
    profile = getattr(job, "profile", None)
    if profile and (root/profile).is_file():
        inputs["profile_file"] = digest(root/profile)
        profile = None
    if config.is_file():
        cfg = project.load_config(root)
        mod = inside(root, cfg["mod"])
        if profile:
            inputs["profile"] = cfg["profiles"][profile]
        if path.is_relative_to(mod):
            refs = cfg.get("dependencies",{})
            inferred = False
            queue = [path.relative_to(mod).as_posix()]
            nodes = {}
            while queue:
                name = queue.pop()
                if name in nodes:
                    continue
                asset = inside(mod, name)
                if not inferred and name.endswith(".gd"):
                    refs = project.references(mod, project.inventory(mod), cfg, [])
                    inferred = True
                nodes[name] = dict(sha=observed(asset), deps=refs.get(name, []),
                                   sources={s:digest(inside(root,s)) for s in cfg.get("generated",{}).get(name,[])})
                queue.extend(refs.get(name, []))
            inputs["nodes"] = nodes
            if not getattr(job, "profile", None):
                name = path.relative_to(mod).as_posix()
                label = cfg.get("assets",{}).get(name,"default")
                inputs["profile"] = [label, cfg.get("profiles",{}).get(label,{})]
        elif job.family != "optimize" and not getattr(job,"profile",None):
            inputs["profile"] = cfg.get("profiles",{}).get("default",{})
    elif profile:
        return None
    if "nodes" not in inputs:
        inputs["sha"] = digest(path)
    return inputs


class Receipts:
    """One bounded, replaceable snapshot per list. Successful checks only."""
    def __init__(self, root, source, fresh):
        self.root = root
        ident = fingerprint(source.relative_to(root).as_posix())
        self.path = inside(root, ".modkit/reviews/"+ident+".json")
        self.before = {}
        self.after = {}
        self.env = None
        self.current = {}
        self.code = fingerprint([str(root),sys.version,
                                 [digest(Path(__file__).with_name(k+".py")) for k in
                                  ("__init__","receipts","review","project","impact","cli","core",
                                   "optimize","asset","worker","godot","intelligence")]])
        if self.path.is_file() and not fresh:
            try:
                data = read(self.path)
                if data.get("schema")==1 and isinstance(data.get("records"),dict):
                    self.before = data["records"]
            except (ValueError,OSError,RecursionError):
                pass

    def observe_project(self, detail):
        # Reuse only full reads from this same review invocation.
        for n, value in detail.get("hashes",{}).items():
            self.current[self.root/detail["mod"]/n] = (detail["stamps"][n], value)

    def observed(self, path):
        if path in self.current:
            stamp, value = self.current[path]
            s = path.stat()
            if stamp == [s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_ino]:
                return value
        return digest(path)

    def key(self, identity, job, recheck=False):
        if job.family not in ("asset","animation","optimize"):
            return None
        try:
            path = resolve(self.root, job.file) if job.family=="optimize" else self.root/job.file
            if not path.is_file() or path.suffix.lower()!=".glb":
                return None
            inputs = files_for(self.root, path, job, digest if recheck else self.observed)
            if not inputs:
                return None
            env = ""
            if job.mode=="validate":
                if self.env is None:
                    self.env = project.environment()
                env = self.env
            return fingerprint([identity,inputs,env,self.code])
        except (ValueError,TypeError,KeyError,OSError,RuntimeError,AttributeError,subprocess.SubprocessError):
            return None

    def lookup(self, key):
        row = self.before.get(key)
        if key and isinstance(row,dict):
            data = row.get("result")
            if (isinstance(data,dict) and isinstance(data.get("metrics"),dict)
                    and isinstance(data.get("details"),dict) and data.get("issues")==[]
                    and row.get("seal")==seal(key,data)):
                return data
        return None

    def remember(self, key, data):
        if key and not data["issues"]:
            self.after[key] = dict(result=data, seal=seal(key,data))

    def commit(self):
        if self.before!=self.after:
            save(self.path,dict(schema=1,records=self.after))

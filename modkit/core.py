"""Shared file policy, reports and tool discovery. No installation side effects."""
import hashlib
import json
import math
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import stat
import sys
import tempfile

VERSION = "1.0"
EXIT = {"passed": 0, "warning": 0, "skipped": 3, "inconclusive": 3, "failed": 1}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def finite(v, low=0):
    return type(v) in (float, int) and math.isfinite(v) and v >= low


def decode(raw):
    def unique(pairs):
        result = {}
        for k, v in pairs:
            need(k not in result, "duplicate JSON key")
            result[k] = v
        return result

    def reject(_):
        raise ValueError("nonfinite JSON value")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)


def read(path):
    data = decode(Path(path).read_text(encoding="utf-8-sig"))
    need(isinstance(data, dict), "expected JSON object in " + Path(path).name)
    return data


def compact(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def linked(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 1024)


def relative(name):
    need(isinstance(name, str) and name and not PureWindowsPath(name).drive
         and not re.search(r'[\\:<>"|?*\x00-\x1f]', name), "unsafe relative path")
    for p in name.split("/"):
        need(p not in ("", ".", "..") and not p.endswith((" ", "."))
             and not re.fullmatch(r"(?i)(?:aux|con|prn|nul|com[1-9¹²³]|lpt[1-9¹²³]|conin\$|conout\$)(?:\..*)?", p), "unsafe path component")
    return name


def inside(root, name):
    root = Path(root)
    need(not linked(root), "linked root refused")
    p = root
    for part in relative(name).split("/"):
        p /= part
        need(not linked(p), "link or reparse point refused: " + p.name)
    return p


def files(root):
    need(root.is_dir() and not linked(root), "expected a real folder: " + root.name)
    for p in sorted(root.iterdir()):
        need(not linked(p), "link or reparse point refused: " + p.name)
        if p.is_dir():
            yield from files(p)
        else:
            need(p.is_file(), "nonregular input")
            yield p


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def save(path, data):
    atomic(path, (json.dumps(data, ensure_ascii=False, allow_nan=False,
                             indent=2, sort_keys=True) + "\n").encode())


def tool(name):
    value = os.getenv("MODKIT_" + name.upper())
    hint = Path(sys.prefix) / "blender.txt"
    if not value and name == "blender" and hint.parent.name == ".runtime" and hint.is_file():
        value = hint.read_text(encoding="utf-8-sig").strip()
    return shutil.which(value or name)


def issue(code, file="", obj=None, expected=None, observed=None, *,
          status="failed", action=None, measurements=None):
    return dict(status=status, code=code, file=str(file) or None, object=obj, rule=code,
                expected=expected, observed=observed, measurements=measurements or {},
                action=action)


def result(metrics=None, issues=None, details=None):
    return {"metrics": {} if metrics is None else metrics,
            "issues": [] if issues is None else issues,
            "details": {} if details is None else details}


def state(data):
    ranks = ["passed", "warning", "skipped", "inconclusive", "failed"]
    return max(["passed"] + [i["status"] for i in data["issues"]], key=ranks.index)


def blocked(data):
    return state(data) not in ("passed", "warning")


def brief_response(payload, root):
    """Keep actionable fields. The saved report and internal counters remain full."""
    command = payload["command"]
    keys = {
        "project inspect": "files changed affected",
        "project validate": "processed reused changed affected",
        "review run": "checks cached passed attention impact dry_run",
        "asset prepare": "output triangles clips plan dry_run",
        "build": "archive verified dry_run",
        "verify": "sha256 verified",
        "godot validate": "errors models adapter_checks samples",
        "godot batch": "errors models adapter_checks samples",
    }
    out = dict(exit=payload["exit"], status=payload["status"])
    metrics = payload["metrics"]
    if command in keys:
        metrics = {k:metrics[k] for k in keys[command].split()
                   if k in metrics and metrics[k] not in ([],None)}
    if metrics:
        out["metrics"] = metrics
    if payload["issues"]:
        out.update(count=payload["count"], issues=[])
        warnings = {}
        for row in payload["issues"]:
            item = {k:row[k] for k in ("status","code","file","object","expected","observed","action")
                    if row.get(k) is not None}
            if root is not None and item.get("file"):
                file_path = Path(item["file"])
                if file_path.is_relative_to(root):
                    item["file"] = file_path.relative_to(root).as_posix()
            if row.get("measurements",{}).get("check"):
                item["check"] = row["measurements"]["check"]
            if item.get("status")=="warning" and item.get("file"):
                file = item.pop("file")
                key = compact(item)
                if key in warnings:
                    warnings[key]["files"].append(file)
                    continue
                item["files"] = [file]
                warnings[key] = item
            out["issues"].append(item)
    return out


def output(command, data, report=None, explicit_exit=None, recorder=None, brief=False, workspace=None):
    status = state(data)
    issues = sorted(data["issues"], key=lambda i: ["failed", "inconclusive", "skipped",
                                                    "warning"].index(i["status"]))
    code = issues[0]["code"] if issues else "OK"
    payload = dict(schema=VERSION, command=command, status=status, code=code,
                   exit=EXIT[status] if explicit_exit is None else explicit_exit,
                   metrics=data["metrics"], count=len(issues), issues=issues, report=None)
    if report:
        payload["report"] = str(report)
        save(report, dict(payload, details=data["details"]))
    payload["issues"] = issues[:4]
    # Bound arbitrary values including node labels from author-supplied assets.
    for i, original in enumerate(payload["issues"]):
        row = dict(original)
        for k, v in original.items():
            if k != "measurements" and len(compact(v)) > 200:
                row[k] = str(v)[:190] + "..."
        payload["issues"][i] = row
    line = compact(brief_response(payload,workspace) if brief else payload)
    if recorder:
        recorder(payload, line+"\n")
    print(line)
    return payload["exit"]

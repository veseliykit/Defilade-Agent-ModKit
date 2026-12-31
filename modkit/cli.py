"""One JSON envelope per invocation. Arguments can follow any subcommand."""
import argparse
import os
import time
from pathlib import Path
import subprocess
import sys
import zipfile
from . import __version__
from .core import inside, issue, read, result, tool, output, need
from .asset import asset, validator, prepare
from .project import init, project, load_config, verify
from .voice import voice
from .intelligence import build_index, context, decide, MODES
from .diagnostics import diagnose
from .metrics import recorder, metrics


class Usage(ValueError):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Usage(message)


def parse(argv):
    common = Parser(add_help=False)
    common.add_argument("--root", type=Path, default=Path.cwd(), help="workspace and output root")
    common.add_argument("--brief", action="store_true", help="compact agent output")
    common.add_argument("--json", action="store_true", help="JSON is the default")
    common.add_argument("--report", action="store_true", help="save full local report")
    common.add_argument("--dry-run", action="store_true")
    common.add_argument("--measure", action="store_true", help="record anonymous local counters")
    common.add_argument("--measure-tokens", action="store_true", help="record stdout o200k_base using a local tokenizer")
    common.add_argument("--no-measure", action="store_true", help="skip local counters for this command")
    common.add_argument("--task", default=os.environ.get("MODKIT_TASK",""), help="group counters by task")
    args, rest = common.parse_known_args(argv)
    parser = Parser(prog="modkit", description="Offline mod preflight. Global options: --brief, --root, --json, --dry-run, --report, --measure, --measure-tokens, --no-measure, --task")
    sub = parser.add_subparsers(dest="family", required=True)
    for group, ops in (("project", ["init","inspect","impact","validate","map"]), ("asset", ["inspect","validate","prepare"]),
                       ("animation", ["inspect","validate"]), ("voice", ["check","prepare","build"])):
        group_parser = sub.add_parser(group).add_subparsers(dest="mode", required=True)
        for op in ops:
            p = group_parser.add_parser(op)
            if group != "project":
                p.add_argument("file", type=Path)
                if group in ("asset","animation"):
                    p.add_argument("--profile", help="JSON file or project profile name")
            elif op == "map":
                p.add_argument("query")
                p.add_argument("--limit",type=int,default=5)
                p.add_argument("--offset",type=int,default=0)
                p.add_argument("--depth",type=int,default=1)
            elif op == "impact":
                p.add_argument("--file",type=Path,help="preview consumers of a payload or source file")
            elif op == "init":
                p.add_argument("--mod", required=True, help="mods/<id>")
            elif op == "validate":
                p.add_argument("--changed-only", action="store_true")
                p.add_argument("--trust-stat", action="store_true")
    ix = sub.add_parser("index", help="update persistent file, symbol and dependency index")
    ix.add_argument("--source", type=Path, help="external read-only directory, separate from --root")
    ix.add_argument("--trust-stat", action="store_true", help="reuse GLB hashes on matching file stamps")
    ix.add_argument("--full", action="store_true")
    ix.add_argument("--validate-assets", action="store_true", help="generic structural GLB checks")
    ctx = sub.add_parser("context", help="query the index or request a source slice")
    ctx.add_argument("query", nargs="+", help="component, or "+"/".join(MODES)+" followed by arguments")
    ctx.add_argument("--limit", type=int, default=40)
    ctx.add_argument("--offset", type=int, default=0)
    ctx.add_argument("--transitive", action="store_true")
    dec = sub.add_parser("decision").add_subparsers(dest="mode", required=True).add_parser("add")
    dec.add_argument("component")
    dec.add_argument("note")
    logs = sub.add_parser("diagnose", help="group Godot or Blender log events")
    logs.add_argument("log", nargs="?", type=Path)
    logs.add_argument("--latest", action="store_true")
    logs.add_argument("--logs", type=Path, default=Path("logs"))
    compare = logs.add_mutually_exclusive_group()
    compare.add_argument("--baseline", type=Path)
    compare.add_argument("--previous", action="store_true")
    stats = sub.add_parser("metrics", help="inspect or enable local counters")
    stats.add_argument("operation", choices=("show","enable","disable","transcript"), default="show", nargs="?")
    stats.add_argument("transcript", nargs="?")
    stats.add_argument("--last", type=int)
    stats.add_argument("--command")
    stats.add_argument("--compare-previous", action="store_true")
    from .blender import add_commands
    add_commands(sub)
    from . import godot
    godot.add_commands(sub)
    from . import engine
    engine.add_commands(sub)
    from . import scenario
    scenario.add_commands(sub)
    from . import live
    live.add_commands(sub)
    from . import optimize
    optimize.add_commands(sub)
    from . import review
    review.add_commands(sub)
    sub.add_parser("doctor")
    sub.add_parser("build")
    sub.add_parser("verify")
    parsed = parser.parse_args(rest, args)
    if parsed.family=="metrics" and (parsed.operation=="transcript")!=bool(parsed.transcript):
        raise Usage("metrics transcript needs a workspace-relative file")
    if parsed.no_measure and (parsed.measure or parsed.measure_tokens):
        raise Usage("--no-measure conflicts with measurement flags")
    if parsed.measure_tokens:
        if parsed.dry_run or parsed.family=="metrics":
            raise Usage("--measure-tokens needs a non-dry measured command")
        parsed.measure = True
    if parsed.report and parsed.dry_run:
        raise Usage("--report writes a file and cannot be combined with --dry-run")
    return parsed


def execute(args):
    family = args.family
    root = args.root.absolute()
    out = inside(root, ".modkit")
    if family=="scenario":
        from . import scenario
        return scenario.process(root,args)
    if family=="review":
        from .review import process
        return process(root,args)
    if family=="optimize":
        from .optimize import process
        return process(root,args)
    if family in ("session","runtime","trace","profile","benchmark"):
        from .live import process
        return process(root,args)
    if family in ("engine","compatibility"):
        from .engine import process
        return process(root,args)
    if family == "godot":
        from .godot import process
        return process(root,args)
    if family == "blender":
        from .blender import process
        return process(root,args)
    if family == "index":
        return build_index(root,args.source,args.full,args.validate_assets,args.dry_run,args.trust_stat)
    if family == "context":
        return context(root,args)
    if family == "decision":
        return decide(root,args.component,args.note,args.dry_run)
    if family == "diagnose":
        return diagnose(root,args)
    if family == "metrics":
        return metrics(root,args)
    if family == "doctor":
        tools = {name:bool(tool(name)) for name in ("blender","ffmpeg","node")}
        tools["khronos"] = validator()
        issues = [issue("optional." + k, expected="available", status="skipped",
                        action="See installation instructions") for k,v in tools.items() if not v]
        return result(dict(version=__version__, python=sys.version.split()[0], **tools), issues)
    if family == "project" and args.mode == "init":
        return init(root, args.mod, args.dry_run)
    if family == "verify":
        return verify(root)
    if family=="project" and args.mode=="map":
        from .architecture import select
        return select(root,args)
    if family=="project" and args.mode=="impact":
        return project(root,"impact",focus=args.file)
    if family in ("project", "build"):
        return project(root, getattr(args,"mode","build"), getattr(args,"changed_only",False), args.dry_run,
                       getattr(args,"trust_stat",False))
    path = root / args.file
    if not path.is_file():
        return result(issues=[issue("input.missing", path, expected="file")])
    if family == "voice":
        return voice(path, args.mode, out, args.dry_run)
    p = {}
    if args.profile:
        value = root/args.profile
        if value.is_file():
            p = read(value)
        else:
            need((root/"modkit.json").is_file(), "profile not found")
            p = load_config(root)["profiles"][args.profile]
    elif (root/"modkit.json").is_file():
        cfg = load_config(root)
        mod = root/cfg["mod"]
        name = path.relative_to(mod).as_posix() if path.is_relative_to(mod) else None
        key = cfg.get("assets", {}).get(name, "default")
        p = cfg.get("profiles", {}).get(key, {})
    if args.mode == "prepare":
        return prepare(path, p, out, args.dry_run)
    return asset(path, p, args.mode == "validate", family == "animation")


def main():
    start, record, brief = time.perf_counter(), None, False

    workspace = None
    def emit(*args, **kwargs):
        return output(*args, **kwargs, recorder=record, brief=brief, workspace=workspace)

    command, ref = "modkit", ""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    try:
        args = parse(sys.argv[1:])
        workspace = args.root.absolute()
        brief = args.brief
        command = (args.family + " " + getattr(args,"mode","")).strip()
        if args.family == "context":
            command += " " + (args.query[0] if args.query[0] in MODES else "get")
        if args.family == "index" and args.source is not None:
            source = (args.root/args.source).resolve(strict=True)
            need(not args.root.resolve().is_relative_to(source),
                 "choose a separate --root outside --source")
        ref = getattr(args, "file", None) or getattr(args, "transcript", None) or "modkit.json"
        record = recorder(args.root.absolute(),args,sys.argv[1:],start)
        data = execute(args)
        report = None
        if args.report or (command=="review run" and not args.dry_run):
            report = inside(args.root.absolute(), ".modkit/reports/" + command.replace(" ","-") + ".json")
            sources = [args.root/ref]
            if hasattr(args, "profile") and args.profile:
                sources.append(args.root/args.profile)
            need(all(report.resolve() != f.resolve() for f in sources), "report would overwrite input")
        return emit(command, data, report)
    except Usage as e:
        return emit(command, result(issues=[issue("cli.arguments", observed=str(e))]), explicit_exit=2)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, OverflowError) as e:
        return emit(command, result(issues=[issue("input.invalid", ref, observed=str(e),
                      action="Review field types, paths and required inputs")]))
    except (OSError, RuntimeError, subprocess.SubprocessError, zipfile.BadZipFile) as e:
        return emit(command, result(issues=[issue("execution.unavailable", ref, status="inconclusive",
                      observed=type(e).__name__, action=str(e) if type(e) is RuntimeError else
                      "Check input access, tool installation and output permissions")]))
    except Exception as e:
        return emit(command, result(issues=[issue("internal.error", ref, status="inconclusive",
                      observed=type(e).__name__)]), explicit_exit=4)

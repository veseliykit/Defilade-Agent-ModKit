"""Black-box tests for the intelligence and measurement CLI. Synthetic inputs only."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1]
SCRIPT = '''class_name Rover
extends Node
var a = preload("res://lib/wheel.gd")
# var fake = preload("res://lib/not_linked.gd")
func start(
    count: int
):
    var src = """shader_type spatial;
func inner_fake():
pass
"""
    return count

func finish():
    pass
'''


class Intelligence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"local"
        self.src = Path(tmp.name)/"sample"
        self.root.mkdir()
        (self.src/"lib").mkdir(parents=True)
        self.code = self.src/"rover.gd"
        self.code.write_text(SCRIPT,encoding="utf-8-sig")
        (self.src/"lib/wheel.gd").write_text('extends Node\nvar part = "hub.glb"\n')
        (self.src/"lib/not_linked.gd").write_text("extends Node\n")
        (self.src/"tool.py").write_text("class Maker:\n    @staticmethod\n    def bake():\n        pass\n")
        self.model = self.src/"hub.glb"
        shutil.copyfile(HERE/"examples/mods/lab_unit/table.glb",self.model)
        self.cache = self.root/".modkit"

    def cli(self,*argv,rc=0,root=None,env=None):
        p = subprocess.run([sys.executable,"-B","-m","modkit","--root",str(root or self.root),*map(str,argv)],
                           cwd=HERE,capture_output=True,timeout=60,env={**os.environ,"MODKIT_TOKEN_MODE":"bytes",**(env or {})})
        self.assertEqual(p.stderr,b"")
        self.assertEqual(p.returncode,rc,p.stdout[:600])
        self.assertEqual(len(p.stdout.splitlines()),1)
        self.output_bytes = len(p.stdout)
        r = json.loads(p.stdout)
        self.assertEqual(r["exit"],rc)
        return r

    def index(self,*args,**kw):
        return self.cli("index","--source",self.src,*args,**kw)["metrics"]

    def test_external_read_only_and_dry_run(self):
        self.index("--dry-run","--measure")
        self.assertFalse(self.cache.exists())
        for path in (self.src,self.src/"temp"):
            self.index("--measure","--report",root=path,rc=1)
            self.assertFalse((path/".modkit").exists())
        self.index()
        self.assertTrue((self.cache/"intel.json").exists())
        self.assertFalse((self.src/".modkit").exists())
        self.assertNotIn("shader_type spatial",(self.cache/"intel.json").read_text())

    def test_symbols_and_slice(self):
        data = self.index()
        self.assertEqual((data["functions"],data["classes"]),(3,2))
        r = self.cli("context","function","rover.gd","Rover.start")["metrics"]
        self.assertEqual((r["start"],r["end"]),(5,12))
        self.assertIn("return count",r["text"])
        self.assertFalse(r["more"])
        py = self.cli("context","function","tool","Maker.bake","--limit","1")["metrics"]
        self.assertEqual(py["text"].strip(),"@staticmethod")
        self.assertTrue(py["more"])
        self.assertEqual(self.cli("context","class","tool","Maker","--offset","1")["metrics"]["end"],4)
        self.assertEqual(self.cli("context","search","fake")["metrics"]["count"],0)
        self.cli("context","function","tool","bake","--limit","0",rc=1)
        self.cli("context","function","tool","unknown",rc=1)
        self.cli("context","search",rc=1)

    def test_ambiguity_and_exact_match(self):
        (self.src/"lib/rover.gd").write_text(SCRIPT)
        self.index()
        self.assertEqual(self.cli("context","function","rover","start",rc=1)["code"],"symbol.ambiguous")
        self.cli("context","function","lib/rover.gd","start")

    def test_graph_changes_and_stale(self):
        self.index()
        self.assertEqual(self.cli("index")["metrics"]["indexed"],0)
        links = self.cli("context","dependencies","rover.gd","--transitive")["metrics"]
        self.assertEqual(links["dependencies"]["items"],["hub.glb","lib/wheel.gd"])
        self.code.write_text(SCRIPT+"\nfunc added():\n    pass\n")
        self.cli("context","rover",rc=3)
        self.cli("context","function","rover","start",rc=1)
        self.model.unlink()
        r = self.cli("index")["metrics"]
        self.assertEqual((r["indexed"],r["changed"]),(1,2))
        diff = self.cli("context","changes")["metrics"]
        self.assertEqual(diff["modified"]["items"],["rover.gd"])
        self.assertIn("lib/wheel.gd",diff["affected"]["items"])
        self.assertEqual(diff["removed"]["items"],["hub.glb"])

    def test_decisions_cycles_config(self):
        (self.root/"modkit.intel.json").write_text(json.dumps({
            "edges":{"hub.glb":["rover.gd"]},"components":{
                "wheels":{"files":["lib/wheel.gd"],"tests":["spin"],"issues":["check pivot"]}}}))
        self.index()
        self.assertEqual(self.cli("context","dependencies","hub","--transitive")["metrics"]["consumers"]["count"],2)
        args = ("decision","add","wheels","Keep the spin axis")
        self.cli(*args,"--dry-run")
        self.assertFalse((self.cache/"decisions.json").exists())
        self.cli(*args)
        self.assertTrue(self.cli(*args)["metrics"]["duplicate"])
        self.assertEqual(self.cli("context","history","wheel.gd")["metrics"]["count"],1)
        self.assertEqual(self.cli("context","wheels")["metrics"]["tests"],["spin"])
        self.cli("decision","add","unlisted","note",rc=1)
        (self.root/"modkit.intel.json").write_text('{"edges":{"x":["y"]}}')
        self.cli("index",rc=1)

    def test_failed_checks_are_not_cached(self):
        self.model.write_bytes(b"invalid")
        self.index("--validate-assets",rc=1)
        self.assertEqual(self.cli("index","--validate-assets",rc=1)["metrics"]["processed"],1)
        self.cli("index","--full","--trust-stat",rc=1)

    def test_model_cache_and_changed_content(self):
        r = self.index("--validate-assets")
        self.assertEqual(r["processed"],1)
        used = self.cli("index","--validate-assets")["metrics"]
        self.assertEqual(used["bytes_hashed"],self.model.stat().st_size)
        if not used["reused"]:
            self.skipTest("Khronos unavailable")
        self.assertEqual(self.cli("index","--validate-assets","--trust-stat")["metrics"]["bytes_hashed"],0)
        old = self.model.stat()
        raw = self.model.read_bytes()
        self.model.write_bytes(b"fail"+raw[4:])
        os.utime(self.model,ns=(old.st_atime_ns,old.st_mtime_ns))
        self.assertEqual(self.cli("index","--validate-assets",rc=1)["metrics"]["processed"],1)

    def test_godot_logs_and_previous(self):
        self.index()
        log = self.root/"session.log"
        warn = "WARNING: Slow frame\n   at: run (engine.cpp:55)\n    [0] start (res://rover.gd:12)\n"
        log.write_text(warn*4+"SCRIPT ERROR: bad value\n  at: bad (res://lib/wheel.gd:1)\n")
        r = self.cli("diagnose",log,rc=1)
        self.assertEqual(r["metrics"]["groups"],2)
        self.assertEqual(r["metrics"]["occurrences"],5)
        self.assertEqual(r["issues"][1]["object"],"Rover.start")
        self.assertEqual(r["issues"][1]["measurements"]["count"],4)
        log.write_text(warn+"WARNING: retry\n")
        m = self.cli("diagnose",log,"--previous")["metrics"]
        self.assertEqual((m["new"],m["existing"],m["cleared"]),(1,1,1))
        log.write_text("Godot Engine v4.6\n")
        self.assertEqual(self.cli("diagnose",log,"--previous")["metrics"]["cleared"],2)

    def test_blender_log_baseline_and_privacy(self):
        self.index()
        base = self.root/"old.log"
        base.write_text("WARNING: orphan\n")
        folder = self.root/"logs"
        folder.mkdir()
        log = folder/"latest.log"
        log.write_text('Blender 5.3\nTraceback (most recent call last):\n'
                       '  File "/tmp/studio/tool.py", line 4, in bake\nValueError: token = sensitive_marker\n')
        r = self.cli("diagnose","--latest","--baseline",base,"--report",rc=1)
        self.assertEqual(r["issues"][0]["object"],"Maker.bake")
        self.assertEqual(r["metrics"]["cleared"],1)
        report = Path(r["report"]).read_text()
        self.assertNotIn("sensitive_marker",report)
        self.assertNotIn("/tmp/studio",report)

    def test_unrecognized_and_missing_history(self):
        log = self.root/"unknown.log"
        log.write_text("ordinary text\n")
        self.cli("diagnose",log,"--no-measure",rc=3)
        log.write_text("WARNING: first\n")
        self.cli("diagnose",log,"--previous","--no-measure",rc=3)
        self.cli("diagnose",log,"--dry-run")
        self.assertFalse(self.cache.exists())
        self.cli("diagnose",log,"--latest",rc=1)
        self.cli("diagnose",log,"--previous","--baseline",log,rc=2)

    def test_incomplete_blender_trace(self):
        path = self.root/"partial.log"
        path.write_text("Blender 5.3\nTraceback (most recent call last):\n")
        self.cli("diagnose",path,rc=3)

    def test_window_comparison(self):
        self.index("--measure")
        self.cli("metrics","--last","1","--compare-previous",rc=1)
        self.cli("index","--measure")
        data = self.cli("metrics","--last","1","--command","index","--compare-previous")["metrics"]
        self.assertIn("total_ms",data["delta_vs_previous"])
        self.assertNotIn("stdout_o200k_base",data["delta_vs_previous"])

    def test_optional_tokenizer(self):
        self.index("--no-measure")
        self.cli("context","rover","--measure-tokens",rc=1,
                 env={"MODKIT_TOKENIZER_MODULE":str(self.root/"missing")})
        self.cli("context","rover","--measure-tokens","--dry-run",rc=2)
        module = Path(os.getenv("MODKIT_TOKENIZER_MODULE",Path(sys.prefix)/"bench/node_modules/js-tiktoken"))
        if not module.is_dir() or not shutil.which("node"):
            self.skipTest("local js-tiktoken unavailable")
        self.cli("context","function","rover","start","--measure-tokens")
        total = self.output_bytes
        r = self.cli("metrics")["metrics"]
        self.assertEqual((r["tokenized_calls"],r["stdout_bytes"]),(1,total))
        self.assertGreater(r["stdout_o200k_base"],0)
        self.assertLess(r["stdout_o200k_base"],total)
        self.assertIsNone(r["codex_tokens"])

    def test_measurement_counts_and_opt_out(self):
        self.index("--no-measure")
        self.assertTrue(self.cli("metrics")["metrics"]["enabled"])
        self.assertEqual(self.cli("metrics")["metrics"]["calls"],0)
        self.cli("metrics","enable")
        self.cli("index")
        size = self.output_bytes
        self.cli("index")
        size += self.output_bytes
        self.cli("decision","add","hub","note \u05d0 confidential_marker")
        size += self.output_bytes
        self.cli("context","missing_value",rc=1)
        size += self.output_bytes
        self.cli("index","--dry-run")
        self.cli("metrics","disable")
        self.cli("index")
        r = self.cli("metrics","--report")["metrics"]
        self.assertEqual((r["calls"],r["repeated_checks"],r["stdout_bytes"]),(4,1,size))
        self.assertEqual(r["statuses"]["failed"],1)
        self.assertEqual(r["index_hits"],10)
        self.assertIsNone(r["codex_tokens"])
        raw = (self.cache/"metrics.jsonl").read_text()
        for value in ("confidential_marker","missing_value","hub",str(self.src)):
            self.assertNotIn(value,raw)
        self.cli("index","--measure")
        self.assertEqual(self.cli("metrics","--last","2")["metrics"]["calls"],2)
        self.assertEqual(self.cli("metrics","--command","index")["metrics"]["calls"],3)
        self.cli("metrics","--last","0",rc=1)
        with (self.cache/"metrics.jsonl").open("a") as out:
            out.write("{\n")
        self.assertEqual(self.cli("metrics")["metrics"]["invalid_records"],1)


if __name__=="__main__":
    unittest.main()

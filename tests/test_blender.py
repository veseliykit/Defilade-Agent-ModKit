"""Black-box Blender and default measurement checks on disposable inputs."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1]
BLENDER = unittest.skipUnless(shutil.which(os.getenv("MODKIT_BLENDER","blender")),"Blender unavailable")


class Studio(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)/"scratch space # {literal}"
        shutil.copytree(HERE/"examples",self.root,ignore=shutil.ignore_patterns(".modkit"))
        self.cache = self.root/".modkit"

    def cli(self,*argv,rc=0,env=None):
        opts = dict(os.environ,MODKIT_TOKEN_MODE="bytes",MODKIT_TASK="")
        opts.update(env or {})
        p = subprocess.run([sys.executable,"-B","-m","modkit","--root",str(self.root),*map(str,argv)],
                           cwd=HERE,capture_output=True,timeout=140,env=opts)
        self.assertEqual(p.stderr,b"")
        self.assertEqual(p.returncode,rc,p.stdout[:900])
        r = json.loads(p.stdout)
        self.assertEqual(r["exit"],rc)
        return r["metrics"]

    def write(self,doc):
        (self.root/"job.json").write_text(json.dumps(doc),encoding="utf-8")

    def test_metrics_default_task_opt_out(self):
        self.assertTrue(self.cli("metrics")["enabled"])
        self.cli("asset","inspect","static.glb","--task","private_review")
        self.cli("asset","inspect","contact.glb",env={"MODKIT_TASK":"private_review"})
        self.cli("asset","inspect","drift.glb")
        self.cli("asset","inspect","drift.glb","--no-measure")
        self.assertEqual(self.cli("metrics","--task","private_review")["calls"],2)
        self.assertEqual(self.cli("metrics")["calls"],3)
        contents = (self.cache/"metrics.jsonl").read_text()
        self.assertNotIn("private_review",contents)
        self.assertNotIn("static.glb",contents)
        self.cli("metrics","disable")
        self.cli("asset","inspect","static.glb")
        self.assertEqual(self.cli("metrics")["calls"],3)
        self.cli("metrics","enable")
        self.cli("asset","inspect","static.glb")
        self.assertEqual(self.cli("metrics")["calls"],4)
        self.cli("index","--measure","--no-measure",rc=2)

    def test_automatic_tokenizer(self):
        path = Path(os.getenv("MODKIT_TOKENIZER_MODULE",Path(sys.prefix)/"bench/node_modules/js-tiktoken"))
        if not path.is_dir() or not shutil.which("node"):
            self.skipTest("local js-tiktoken unavailable")
        self.cli("asset","inspect","static.glb",env={"MODKIT_TOKEN_MODE":"auto"})
        stats = self.cli("metrics")
        self.assertEqual(stats["tokenized_calls"],1)
        self.assertGreater(stats["stdout_o200k_base"],0)
        self.assertIsNone(stats["codex_tokens"])

    def test_dry_runs_are_pure(self):
        self.cli("blender","apply","static.glb","--recipe","studio.json","--dry-run")
        self.cli("blender","batch","studio-batch.json","--dry-run")
        self.assertFalse(self.cache.exists())

    def test_invalid_recipe_and_views(self):
        for step in (dict(op="run",object="Stand"),dict(op="decimate",object="Stand",ratio=2),
                     dict(op="transform",object="Rotor",location=[1,2]),dict(op="rename",object="Rotor")):
            self.write({"steps":[step]})
            self.cli("blender","apply","static.glb","--recipe","job.json",rc=1)
        self.cli("blender","preview","static.glb","--views","../../other",rc=1)
        self.cli("blender","preview","static.glb","--size","16384",rc=1)
        self.cli("blender","inspect","static.glb",rc=3,env={"MODKIT_BLENDER":"nonexistent_blender_binary"})
        self.assertFalse((self.cache/"blender").exists())

    @BLENDER
    def test_inspect_cache_and_index(self):
        self.cli("index")
        args = ["blender","inspect","@/static.glb","--object","Rotor"]
        a = self.cli(*args)
        self.assertEqual(a["focus"]["parent"],"Stand")
        self.assertEqual(a["blender_runs"],1)
        b = self.cli(*args)
        self.assertEqual((b["reused"],b["blender_runs"]),(1,0))
        self.assertGreater(b["cached_work_ms"],0)
        self.assertEqual(self.cli(*args,"--fresh")["blender_runs"],1)
        shutil.copyfile(self.root/"contact.glb",self.root/"static.glb")
        self.cli(*args,rc=1)

    @BLENDER
    def test_apply_export_roundtrip(self):
        src = self.root/"static.glb"
        before = hashlib.sha256(src.read_bytes()).digest()
        r = self.cli("blender","apply",src,"--recipe","studio.json")
        folder = Path(r["output"])
        self.assertEqual((r["steps"],r["triangles"],r["blender_runs"]),(5,48,2))
        self.assertEqual(self.cli("metrics")["blender_runs"],2)
        self.assertTrue((folder/"sheet.png").read_bytes().startswith(b"\x89PNG"))
        self.assertTrue((folder/"model.blend").is_file())
        m = self.cli("blender","inspect",folder/"model.blend","--object","Locator")
        self.assertEqual(m["focus"]["parent"],"Rotor")
        self.assertEqual(self.cli("asset","inspect",folder/"model.glb")["clips"],1)
        self.assertEqual(before,hashlib.sha256(src.read_bytes()).digest())

    @BLENDER
    def test_append_pivot_rename_lod(self):
        self.write({"steps":[dict(op="append",object="Stop",file="static.glb",name="Copy"),
                            dict(op="rename",object="Copy",name="Panel"),
                            dict(op="pivot",object="Panel",offset=[.5,0,0]),
                            dict(op="decimate",object="Panel",ratio=.7)]})
        m = self.cli("blender","apply","static.glb","--recipe","job.json")
        self.assertIn("Panel",m["mesh_names"])
        self.assertLess(m["triangles"],48)
        self.assertGreater(m["triangles"],36)

    @BLENDER
    def test_failed_export_not_promoted(self):
        self.write({"profile":{"max_triangles":10}})
        self.cli("blender","apply","static.glb","--recipe","job.json",rc=1)
        self.assertFalse(list((self.cache/"blender").rglob("model.glb")))
        self.write({"steps":[dict(op="attach",object="Stand",base="Rotor",offset=[0,0,0])]})
        self.cli("blender","apply","static.glb","--recipe","job.json",rc=1)
        self.assertFalse(list((self.cache/"blender").rglob("receipt.json")))

    @BLENDER
    def test_batch_selective_refresh(self):
        args = ["blender","batch","studio-batch.json"]
        a = self.cli(*args)
        self.assertEqual((a["jobs"],a["rendered_views"],a["blender_runs"]),(3,8,1))
        self.assertEqual(self.cli(*args)["reused"],3)
        (Path(a["outputs"][1])/"sheet.png").write_bytes(b"damaged")
        c = self.cli(*args)
        self.assertEqual((c["reused"],c["blender_runs"],c["rendered_views"]),(2,1,4))
        self.assertEqual(self.cli("metrics")["cache_hits"],5)

    @BLENDER
    def test_batch_isolated_failure(self):
        self.write({"jobs":[{"source":"static.glb","object":"Absent"},{"source":"contact.glb"}]})
        m = self.cli("blender","batch","job.json",rc=1)
        self.assertEqual((m["failed_jobs"],len(m["outputs"])),(1,1))
        self.assertEqual(self.cli("blender","batch","job.json",rc=1)["reused"],1)

    @BLENDER
    def test_compare_gate(self):
        opts = ["--views","hero","--size","160","--style","clay","--max-change","0"]
        a = self.cli("blender","compare","static.glb","static.glb",*opts)
        self.assertEqual(a["changed_fraction"],0)
        b = self.cli("blender","compare","static.glb","contact.glb",*opts,rc=1)
        self.assertGreater(b["changed_fraction"],0)
        self.assertTrue((Path(b["output"])/"sheet.png").exists())


if __name__=="__main__":
    unittest.main()

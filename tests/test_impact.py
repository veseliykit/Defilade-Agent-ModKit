from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import json
import shutil
import os

from modkit import cli, metrics
from modkit.core import read, save, result
from modkit.impact import closure
from modkit.project import project


class ImpactTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        example=Path(__file__).resolve().parents[1]/"examples"
        for name in ("modkit.json","static.glb","bake.json"):
            shutil.copyfile(example/name,self.root/name)
        shutil.copytree(example/"mods",self.root/"mods")
        self.mod=self.root/"mods/lab_unit"
        self.cfg=self.root/"modkit.json"
        cfg=read(self.cfg)
        cfg["profiles"]["rotor"]={}
        save(self.cfg,cfg)
        self.jobs=self.root/"review.json"
        save(self.jobs,dict(checks={"first":["asset","inspect","mods/lab_unit/table.glb"],
                                   "second":["optimize","audit","static.glb"]}))

    def invoke(self,*args):
        return cli.execute(cli.parse([*args,"--root",str(self.root)]))

    def run_list(self,*flags):
        return self.invoke("review","run","review.json",*flags)

    def test_graph_cycle_and_removed_edge(self):
        self.assertEqual(closure({"a"},{"b":["a"],"a":["b"]},{"c":["b"]}),{"a","b","c"})

    def test_impact_projection(self):
        response=self.invoke("project","impact","--file","bake.json")
        m=response["metrics"]
        self.assertEqual(m["affected"],["main.gd","table.glb"])
        self.assertEqual(m["factions"],["demo"])
        self.assertEqual(m["units"],["lab_unit"])
        self.assertFalse((self.root/".modkit/index.json").exists())
        with self.assertRaises(ValueError):
            self.invoke("project","impact","--file","../unsafe")

    def test_source_staleness_and_read_only(self):
        with patch("modkit.project.asset",return_value=result()):
            project(self.root,"validate")
            cache=self.root/".modkit/index.json"
            original=cache.read_bytes()
            (self.root/"bake.json").write_text("{}")
            data=project(self.root,"impact")
            self.assertEqual(data["metrics"]["sources"],["bake.json"])
            self.assertEqual(data["metrics"]["stale"],["table.glb"])
            self.assertEqual(data["metrics"]["units"],["lab_unit"])
            self.assertEqual(cache.read_bytes(),original)
            for _ in range(2):
                out=project(self.root,"validate",True)
                self.assertIn("generated.stale",{r["code"] for r in out["issues"]})
            (self.mod/"table.glb").write_bytes(b"new")
            self.assertFalse(project(self.root,"validate",True)["issues"])

    def test_profile_and_inventory_invalidation(self):
        with patch("modkit.project.asset",return_value=result()):
            project(self.root,"validate")
            self.assertFalse(project(self.root,"impact")["details"]["impact"]["affected"])
            cfg=read(self.cfg)
            cfg["profiles"]["rotor"]={"max_triangles":500}
            cfg["units"]={"other":["main.gd"]}
            cfg["factions"]={"blue":["other"]}
            save(self.cfg,cfg)
            impact=project(self.root,"impact")["details"]["impact"]
            self.assertEqual(impact["profiles"],["table.glb"])
            self.assertEqual(impact["units"],["lab_unit","other"])
            self.assertEqual(impact["factions"],["blue","demo"])
            (self.mod/"table.glb").unlink()
            impact=project(self.root,"impact")["details"]["impact"]
            self.assertEqual(impact["removed"],["table.glb"])
            self.assertIn("main.gd",impact["affected"])

    def test_project_result_corruption_rechecked(self):
        with patch("modkit.project.asset",return_value=result()):
            project(self.root,"validate")
            path=self.root/".modkit/index.json"
            state=read(path)
            state["records"]["table.glb"]["data"]["metrics"]["bad"]=1
            save(path,state)
            self.assertEqual(project(self.root,"validate",True)["metrics"]["processed"],1)

    def test_plan_cold_warm_and_fresh(self):
        self.assertEqual(self.invoke("review","plan","review.json")["metrics"]["run"],2)
        self.assertFalse((self.root/".modkit").exists())
        self.assertEqual(self.run_list()["metrics"]["processed"],2)
        plan=self.invoke("review","plan","review.json")
        self.assertEqual(plan["metrics"]["cached"],2)
        self.assertEqual(self.run_list()["metrics"]["cached"],2)
        self.assertEqual(self.run_list("--fresh")["metrics"]["processed"],2)
        (self.root/"bake.json").write_text("{}")
        self.assertEqual(self.run_list()["details"]["executed"],["first"])
        cfg=read(self.cfg)
        cfg["profiles"]["rotor"]={"max_triangles":500}
        save(self.cfg,cfg)
        self.assertEqual(self.run_list()["details"]["executed"],["first"])

    def test_transitive_invalidation_and_same_stamp(self):
        cfg=read(self.cfg)
        cfg["dependencies"]["table.glb"]=["main.gd"]
        save(self.cfg,cfg)
        self.run_list()
        target=self.mod/"main.gd"
        stamp=target.stat()
        target.write_bytes(target.read_bytes().replace(b"MODEL",b"Model"))
        os.utime(target,ns=(stamp.st_atime_ns,stamp.st_mtime_ns))
        self.assertEqual(self.run_list()["details"]["executed"],["first"])

    def test_modified_flags_and_receipt_corruption(self):
        self.run_list()
        jobs=read(self.jobs)
        jobs["checks"]["second"]+=["--copies","2"]
        save(self.jobs,jobs)
        self.assertEqual(self.run_list()["details"]["executed"],["second"])
        path=next((self.root/".modkit/reviews").glob("*.json"))
        store=read(path)
        next(iter(store["records"].values()))["result"]["metrics"]["triangles"]=0
        save(path,store)
        self.assertEqual(self.run_list()["metrics"]["processed"],1)
        path.write_text("{",encoding="utf-8")
        self.assertEqual(self.run_list()["metrics"]["processed"],2)

    def test_failures_never_cached(self):
        jobs=read(self.jobs)
        jobs["checks"]["second"]+=["--budget","1"]
        save(self.jobs,jobs)
        self.assertTrue(self.run_list()["issues"])
        r=self.run_list()
        self.assertEqual(r["details"]["executed"],["second"])
        self.assertEqual(r["issues"][0]["code"],"optimize.budget")
        (self.mod/"table.glb").unlink()
        self.assertEqual(self.run_list()["metrics"]["cached"],0)

    def test_validator_changes_invalidate(self):
        save(self.jobs,dict(checks={"a":["asset","validate","static.glb"]}))
        with patch("modkit.cli.asset",return_value=result()) as validate, \
             patch("modkit.project.environment",side_effect=["v1","v1","v2"]):
            self.run_list()
            self.assertEqual(self.run_list()["metrics"]["cached"],1)
            self.assertEqual(self.run_list()["metrics"]["cached"],0)
            self.assertEqual(validate.call_count,2)

    def test_brief_preserves_report(self):
        with patch("sys.argv",["modkit","review","run","review.json","--brief","--root",str(self.root),"--no-measure"]), \
             patch("builtins.print") as emit:
            self.assertEqual(cli.main(),0)
        data=json.loads(emit.call_args.args[0])
        self.assertNotIn("report",data)
        full=read(self.root/".modkit/reports/review-run.json")
        self.assertEqual(full["metrics"]["checks"],data["metrics"]["checks"])
        self.assertIn("second",full["details"]["checks"])

    def test_transcript_content_not_echoed(self):
        path=self.root/"events.json"
        save(path,dict(events=[dict(kind=k,text="private-message") for k in ["request","patch","tool","final"]]))
        with patch("modkit.metrics.tokenizer",return_value="local"), \
             patch("modkit.metrics.subprocess.run") as proc:
            proc.return_value.stdout=b"[3,3,3,3]"
            r=self.invoke("metrics","transcript","events.json")
            self.assertEqual(r["metrics"]["visible_o200k_base"],12)
            self.assertNotIn("private-message",str(r))
        save(path,dict(events=[dict(kind="unsupported",text="x")]))
        with self.assertRaises(ValueError):
            metrics.transcript(self.root,"events.json")

    def test_scoped_project_excludes_unrelated_units(self):
        cfg=read(self.cfg)
        cfg["units"]["unrelated"]=["mod.json"]
        cfg["factions"]["other"]=["unrelated"]
        save(self.cfg,cfg)
        save(self.jobs,dict(checks={"delta":["project","inspect"]}))
        impact=self.invoke("project","impact","--file","table.glb")["metrics"]
        self.assertEqual(impact["units"],["lab_unit"])
        self.assertEqual(impact["factions"],["demo"])
        r=self.run_list("--focus","models/no.glb")
        self.assertEqual(r["issues"][0]["code"],"review.focus")
        r=self.run_list("--focus","mods/lab_unit/table.glb")
        self.assertEqual(r["metrics"]["impact"]["units"],["lab_unit"])
        self.assertEqual(r["metrics"]["impact"]["factions"],["demo"])

    def test_numeric_keys_survive_disk_roundtrip(self):
        with patch("modkit.project.asset",return_value=result(details={"mapping":{2:"two",10:"ten"}})):
            project(self.root,"validate")
            self.assertEqual(project(self.root,"validate",True)["metrics"]["reused"],1)
        with patch("modkit.cli.asset",return_value=result(details={"mapping":{10:"ten",2:"two"}})):
            self.run_list()
            self.assertEqual(self.run_list()["metrics"]["cached"],2)

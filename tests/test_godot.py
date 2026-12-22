"""Synthetic tests for the Windows host integration. No retail binary is required."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from modkit import godot
from modkit.cli import parse
from modkit.core import digest, read, save, state


HERE = Path(__file__).resolve().parents[1]
MODEL = HERE/"examples/mods/lab_unit/table.glb"


class GodotPlan(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)/"author"
        self.root.mkdir()
        self.game = Path(temp.name)/"host"
        for key in (*godot.HOST,godot.PACK,*("mods/DefiladeSE/"+s for s in godot.SDK)):
            f = self.game/key
            f.parent.mkdir(parents=True,exist_ok=True)
            f.write_bytes(b"fixture")

    def options(self,*args):
        return parse(["--root",str(self.root),"godot",*args,"--game",str(self.game),"--dry-run"])

    def test_dry_runs_are_read_only(self):
        with patch.object(godot,"launch",side_effect=AssertionError):
            for mode in ("doctor","inspect","preview","validate"):
                args = self.options(mode,*([str(MODEL)] if mode!="doctor" else []))
                metrics = godot.process(self.root,args)["metrics"]
                self.assertEqual(metrics["game_runs"],0)
                self.assertEqual(metrics["jobs"],int(mode!="doctor"))
        self.assertEqual(list(self.root.iterdir()),[])

    def test_install_checks(self):
        args = self.options("doctor")
        with self.assertRaises(ValueError):
            godot.process(self.game,args)
        (self.game/godot.HOST[0]).unlink()
        with self.assertRaises(ValueError):
            godot.process(self.root,args)

    def test_profiles(self):
        for p in ({"other":1},{"samples":122},{"min_motion":-1},{"clip":""},
                  {"driver":{"label":"a","script":"../bad.gd","pivot":"b"}},
                  {"probe":"hidden"},{"moving":["a"],"fixed":["a"]}):
            with self.subTest(p=p), self.assertRaises(ValueError):
                godot.validate_profile(p,"lab",None)
        godot.validate_profile({"required":["Stop"],"loop":True,"clip":"Turn","samples":11},None,None)

    def test_explicit_code_only(self):
        for opts in (["--headless"],["--expect","ok"],["--self-test"],["--adapter",str(MODEL)],
                     ["--mod",str(MODEL.parent),"--self-test"]):
            with self.assertRaises(ValueError):
                godot.process(self.root,self.options("validate",str(MODEL),*opts))
        save(self.root/"jobs.json",{"jobs":[{"source":str(MODEL),"mod":"injected"}]})
        with self.assertRaises(ValueError):
            godot.process(self.root,self.options("batch","jobs.json"))

    def test_limits(self):
        for opts in (["--seconds","121"],["--phase","nan"],["--phase","-0.1"],["--timeout","3"]):
            with self.assertRaises(ValueError):
                godot.process(self.root,self.options("preview",str(MODEL),*opts))
        for jobs in ([],[{"source":str(MODEL)}]*65):
            save(self.root/"jobs.json",{"jobs":jobs})
            with self.assertRaises(ValueError):
                godot.process(self.root,self.options("batch","jobs.json"))

    def test_staged_copy_and_refresh(self):
        args = self.options("validate",str(MODEL))
        jobs = godot.plan(self.root,args,None,None,None)
        pack,created = godot.cached_pack(self.game,self.root,False)
        self.assertTrue(created)
        self.assertFalse(pack.samefile(self.game/godot.PACK))
        self.assertFalse(godot.cached_pack(self.game,self.root,False)[1])
        self.assertTrue(godot.cached_pack(self.game,self.root,True)[1])
        host = self.root/"session"
        host.mkdir()
        bridge = godot.stage(self.game,pack,host,(None,None),None,jobs,"local")
        request = read(bridge/"request.json")
        f = Path(request["jobs"][0]["source"])
        self.assertTrue(f.is_relative_to(host))
        self.assertFalse(f.samefile(MODEL))
        self.assertEqual(digest(f),digest(MODEL))
        self.assertEqual(digest(bridge/"main.gd"),digest(HERE/"modkit/runtime.gd"))
        self.assertEqual(read(bridge/"mod.json")["depends"],[])


class GameEvidence(unittest.TestCase):
    def setUp(self):
        self.job = dict(source="sample.glb",index=0,profile={},triangles=36,sha="a")
        self.clip = dict(clip="Turn",samples=9,moving=["Rotor"],end_delta=0.0,unresolved=[],
                         tracks=1,trace=[[i/8,0] for i in range(9)])
        self.row = dict(name="sample.glb",index=0,faults=[],meshes=3,triangles=36,
                        clips=[self.clip],animations=1)
        self.response = dict(nonce="abc",game=True,online=False,isolated=True,
                             engine="test",display="Windows",jobs=[self.row])

    def check(self,log="[version] v1.2.3",expect=()):
        return godot.evaluate([self.job],self.response,"abc",log,"lab",expect)

    def test_receipt_requires_host_and_identity(self):
        for key,value in (("nonce","old"),("online",True),("isolated",False),("game",False),
                          ("jobs",[]),("engine",None),("display","headless")):
            with patch.dict(self.response,{key:value}):
                self.assertEqual(state(self.check()),"inconclusive")
        self.assertEqual(state(self.check("")),"inconclusive")

    def test_display_matches_requested_mode(self):
        with patch.dict(self.response,{"display":"headless"}):
            result = godot.evaluate([self.job],self.response,"abc","[version] v1.2.3","lab",[],True)
            self.assertEqual(state(result),"passed")
        result = godot.evaluate([self.job],self.response,"abc","[version] v1.2.3","lab",[],True)
        self.assertEqual(state(result),"inconclusive")

    def test_incomplete_pose_or_clip(self):
        with patch.dict(self.clip,{"samples":8}):
            self.assertEqual(state(self.check()),"inconclusive")
        for key,value in (("name","other"),("index",2),("animations",2),("meshes",0)):
            with patch.dict(self.row,{key:value}):
                self.assertEqual(state(self.check()),"inconclusive")
        self.assertEqual(self.check()["metrics"]["samples"],9)

    def test_adapter_and_driver_need_evidence(self):
        for profile in ({"probe":"test"},{"driver":{"pivot":"Root"}}):
            with patch.dict(self.job,{"profile":profile}):
                self.assertEqual(state(self.check()),"inconclusive")

    def test_scoped_exact_marker(self):
        text = "[version] v1.2.3\n[INFO] [lab] check true\n[INFO] [other] extra"
        self.assertEqual(state(self.check(text,["check true"])),"passed")
        for marker in ("check","extra","check false"):
            self.assertEqual(state(self.check(text,[marker])),"failed")

    def test_import_mismatch_and_runtime_fault(self):
        with patch.dict(self.row,{"triangles":2}):
            self.assertEqual(self.check()["issues"][0]["code"],"godot.triangles")
        self.row["faults"].append(dict(code="godot.mount",object="Mount",expected=[0],observed=[1],phase=0.5))
        r = self.check()
        self.assertEqual(state(r),"failed")
        self.assertEqual(r["issues"][0]["measurements"]["phase"],0.5)

    def test_log_parsing(self):
        lines = godot.diagnostics("STATUS: fine\nERROR: Bad texture\nSCRIPT ERROR: token=private")
        self.assertEqual(len(lines),2)
        self.assertNotIn("private",lines[-1])

    def test_only_exact_shutdown_census_is_separated(self):
        message = "ERROR: 22 resources still in use at exit (run with --verbose for details)."
        errors = ["ERROR: Invalid image","SCRIPT ERROR: bad","ERROR: resources still in use at exit"]
        self.assertEqual(godot.split_shutdown([message,*errors]),([message],errors))

    def test_reject_incomplete_ledger(self):
        for changes in ({"trace":[]},{"tracks":0},{"unresolved":["missing"]}):
            with patch.dict(self.clip,changes):
                self.assertEqual(state(self.check()),"inconclusive")
        with patch.dict(self.job,{"profile":{"clip":"Different"}}):
            self.assertEqual(state(self.check()),"inconclusive")

    def test_metrics_across_versions(self):
        from modkit.metrics import summary
        event = dict(command="godot batch",status="passed",request="q",elapsed_ms=1200)
        for k in ("argv_bytes","stdout_bytes","issues","checked","cache_hits","index_hits",
                  "hashed_bytes","log_bytes","errors","occurrences","groups"):
            event[k] = 0
        data = summary([event,dict(event,game_runs=1,game_ms=1044.4,godot_samples=27)])
        self.assertEqual((data["game_runs"],data["game_ms"],data["godot_samples"]),(1,1044.4,27))

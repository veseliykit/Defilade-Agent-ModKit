"""Synthetic API snapshots. No installed game or proprietary fixture is needed."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from modkit import engine
from modkit.cli import parse, execute
from modkit.core import save, state
from modkit.intelligence import build_index

HEADER = '# Built-in events:\n#   "unit_arrived" (actor: Node)\n# ---\n# "ignore" ()'
RAW = dict(sdk="fixture",api_version="2",in_match=False,bases={"game/demo.gd":"Node"},
           sections={"game/demo.gd":[["property","speed",[],"float",0,False]],
                     "godot/Camera3D":[["property","fov",[],"float",0,False]],
                     "sdk":[["method","get_camera",[],"Camera3D",0,False],
                            ["method","get_game",[],"Node",0,False],
                            ["method","on",["event:String","cb:Callable"],"void",0,False]]})


class Engine(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)/"work"
        self.src = Path(temp.name)/"release"
        self.src.mkdir()
        self.code = self.src/"view.gd"
        self.code.write_text('api.get_camera()\napi.on("unit_arrived", on_spawn)\n')
        (self.src/"entry.gd").write_text('var script = load("view.gd")\n')
        build_index(self.root,self.src)
        self.data = engine.snapshot_data(deepcopy(RAW),dict(game="1",engine="host"),HEADER)
        self.key = engine.store(self.root,self.data)[0]

    def run_cli(self,*cmd):
        return execute(parse(["--root",str(self.root),*cmd]))

    def test_exact_lookup_and_missing(self):
        result = self.run_cli("engine","inspect","sdk.get_game","speed")["metrics"]
        self.assertEqual([x["id"] for x in result["matches"]],["sdk.get_game","game/demo.gd.property.speed"])
        self.assertEqual(state(self.run_cli("engine","inspect","unknown")),"warning")

    def test_scope_and_type_edges(self):
        result = self.run_cli("engine","related","sdk.get_camera")["metrics"]
        self.assertIn("type member",[i["via"] for i in result["matches"]])
        self.assertEqual(self.run_cli("engine","search","camera","--scope","sdk")["metrics"]["total"],1)
        self.assertEqual(self.run_cli("engine","events")["metrics"]["total"],1)
        self.assertTrue(self.run_cli("engine","capabilities")["metrics"]["declared"]["sdk.get_camera"])

    def test_pages(self):
        self.assertEqual(self.run_cli("engine","search","get","--limit","1")["metrics"]["next_offset"],1)
        with self.assertRaises(ValueError):
            self.run_cli("engine","search","x","--limit","100")

    def test_version_identity_and_diff(self):
        self.assertEqual(engine.store(self.root,self.data),(self.key,None))
        with self.assertRaises(ValueError):
            self.run_cli("engine","diff")
        new = deepcopy(self.data)
        new["game"] = "2"
        new["members"].pop("sdk.get_camera")
        new["members"]["sdk.on"][2].append("extra:int")
        new["members"]["event.new"] = ["event","new",[],"void",0,False]
        new["bases"]["game/demo.gd"] = "Node3D"
        self.assertEqual(engine.store(self.root,new)[1],self.key)
        diff = self.run_cli("engine","diff")["metrics"]
        self.assertEqual(diff["counts"],dict(removed=1,added=1,changed=1,base=1))
        self.assertEqual(diff["versions"]["game"],["1","2"])
        result = self.run_cli("compatibility","check","--against","previous")
        self.assertEqual(state(result),"failed")
        self.assertEqual(result["details"]["affected"],["view.gd"])
        self.assertEqual(result["details"]["consumers"],["entry.gd"])
        self.assertEqual({i["code"] for i in result["issues"]},{"compatibility.missing","compatibility.signature"})

    def test_integrity(self):
        save(self.root/engine.STORE/(self.key+".json"),dict(self.data,sdk="edited"))
        with self.assertRaises(ValueError):
            self.run_cli("engine","inspect")
        with self.assertRaises(ValueError):
            engine.fetch(self.root,"../outside")

    def test_static_review(self):
        result = self.run_cli("compatibility","report")
        self.assertEqual(state(result),"passed")
        self.assertEqual(result["metrics"]["references"],3)
        self.assertEqual(result["details"]["references"]["sdk.on"][0]["line"],2)
        self.assertEqual(state(self.run_cli("compatibility","check","--receiver","other")),"inconclusive")

    def test_direct_calls_only(self):
        code = '# api.fake()\n"api.false()"\nxapi.fake()\napi.on(name,cb)\napi . get_game ()'
        self.assertEqual(list(engine.references(code,"api")),[("sdk.on",4),("event.?",4),("sdk.get_game",5)])

    def test_author_requirements(self):
        save(self.root/"modkit.engine.json",{"requires":{"entry.gd":["game/demo.gd.property.other"]}})
        self.assertEqual(state(self.run_cli("compatibility","check")),"warning")
        save(self.root/"modkit.engine.json",{"requires":{"../wrong.gd":["unknown"]}})
        with self.assertRaises(ValueError):
            self.run_cli("compatibility","check")

    def test_stale_content(self):
        self.code.write_text("changed")
        with self.assertRaises(ValueError):
            self.run_cli("compatibility","check")

    def test_stale_set(self):
        (self.src/"extra.gd").write_text("pass")
        with self.assertRaises(ValueError):
            self.run_cli("compatibility","check")

    def test_duplicate_declarations(self):
        raw = deepcopy(RAW)
        v = raw["sections"]["game/demo.gd"]
        v.extend([v[0],["property","speed",[],"int",0,False]])
        a = engine.snapshot_data(raw,dict(game="1",engine="host"),HEADER)
        v.reverse()
        b = engine.snapshot_data(raw,dict(game="1",engine="host"),HEADER)
        self.assertEqual(a,b)
        self.assertEqual(len(a["members"]),len(self.data["members"])+1)

    def test_no_live_match(self):
        with self.assertRaises(ValueError):
            engine.snapshot_data(dict(RAW,in_match=True),dict(game="1",engine="host"),HEADER)

    def test_reuse_and_refresh(self):
        game = self.root.parent/"fixture"
        for name in (*engine.godot.HOST,engine.godot.PACK,*("mods/DefiladeSE/"+s for s in engine.godot.SDK)):
            f = game/name
            f.parent.mkdir(parents=True,exist_ok=True)
            f.write_text(HEADER)
        def run(*flags):
            return self.run_cli("engine","snapshot","--game",str(game),"--reuse",*flags)
        def probe(*args,**kw):
            return engine.result(dict(game="1",engine="host",game_runs=1,game_ms=1,staging_ms=1,
                                      errors=0,log_bytes=0,pack_copied=False),details=dict(inventory=RAW))
        self.assertTrue(run("--dry-run")["metrics"]["dry_run"])
        with patch.object(engine.godot,"process",side_effect=probe) as mock:
            self.assertEqual(run()["metrics"]["reused"],0)
            self.assertEqual(run()["metrics"]["game_runs"],0)
            (game/engine.godot.PACK).write_bytes(b"edited")
            self.assertEqual(run()["metrics"]["reused"],0)
            run("--refresh-pack")
            self.assertEqual(mock.call_count,3)

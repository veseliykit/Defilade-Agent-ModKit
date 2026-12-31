"""Portable contract checks. Real game validation stays in a separate workspace."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from modkit import engine, scenario
from modkit.cli import parse, execute
from modkit.core import save, state


class Toolkit09(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.src=self.root/"project"
        self.src.mkdir()
        self.spec={"name":"drill","steps":[{"id":"ready","frames":2,"expect":{"proof.count":{"min":1,"max":5}}}]}

    def cli(self,*args):
        return execute(parse([*args,"--root",str(self.root)]))

    def capture(self,value=1):
        raw=dict(in_match=False,api_version="2",sdk="1",bases={},sections={
            "sdk":[["method",k,[],"Node",0,False] for k in ("get_camera","get_game")],
            "game/scripts/x.gd":[]},enums={"game/scripts/x.gd":{"Kind":{"UNIT":value}}})
        return engine.store(self.root,engine.snapshot_data(raw,{"game":"1","engine":"4"},""))[0]

    def learn(self,*flags):
        return self.cli("engine","learn","units","--ref","game/scripts/x.gd.enum.Kind","--note","example",*flags)

    def test_enum_diff(self):
        self.capture()
        self.assertIn("UNIT",self.cli("engine","inspect","Kind","--kind","enum")["metrics"]["matches"][0]["signature"])
        self.capture(2)
        self.assertEqual(self.cli("engine","diff")["metrics"]["counts"],{"changed":1})

    def test_note_invalidation(self):
        self.capture()
        self.assertEqual(self.learn("--dry-run")["metrics"]["added"],0)
        self.assertFalse((self.root/".modkit/engine/knowledge.json").exists())
        self.assertEqual(self.learn()["metrics"]["added"],1)
        self.assertEqual(self.learn()["metrics"]["added"],0)
        self.capture(2)
        r=self.cli("engine","explain","units")
        self.assertEqual(r["metrics"]["stale"],1)
        self.assertIn("declaration",r["metrics"]["observations"][0]["stale"])

    def test_attachment(self):
        self.capture()
        f=self.root/"e.json"
        save(f,dict(ok=True))
        self.learn("--evidence",f.name)
        self.assertEqual(self.cli("engine","explain","units")["metrics"]["stale"],0)
        save(f,dict(ok=False))
        self.assertEqual(self.cli("engine","explain","units")["metrics"]["stale"],1)
        with self.assertRaises(ValueError):self.learn("--example","../file")

    def index(self):
        (self.src/"actor.gd").write_text("func run():pass\n")
        (self.src/"view.gd").write_text("func draw():pass\n")
        (self.src/"menu.gd").write_text('func open():\n    api.on("match_started",boot)\n    net.actor.run()\n    r.draw()\n    # actor.draw()\n    var s="x.run()"\n')
        (self.src/"main.gd").write_text('func boot():\n    var factory=api.load_script("actor.gd")\n    actor=factory.new()\n    actor.call("run")\n')
        save(self.root/"modkit.intel.json",{"components":{"actors":{"files":["actor.gd"],"tests":["walk.json"]}}})
        self.cli("index","--source","project")

    def test_map(self):
        self.index()
        r=self.cli("project","map","run")["details"]
        self.assertEqual(r["tests"],["walk.json"])
        self.assertEqual(r["consumers"],["main.gd","menu.gd"])
        self.assertEqual({x[-1] for x in r["calls"]},{"binding","alias"})
        self.assertEqual(len(r["calls"]),2)
        m=self.cli("project","map","menu")["details"]
        self.assertEqual(m["events"][0][1:3],["match_started","boot"])
        self.assertNotIn("view.gd",m["uses"])
        self.assertEqual(len(m["calls"]),2)

    def test_map_stale_and_reindex(self):
        self.index()
        (self.src/"actor.gd").write_text("func other():pass")
        with self.assertRaises(ValueError):self.cli("project","map","actor")
        self.cli("index")
        self.assertEqual(self.cli("project","map","actor")["details"]["calls"],[])

    def test_ambiguous(self):
        self.index()
        (self.src/"other.gd").write_text('func boot():\n    actor=load("view.gd").new()\n')
        (self.src/"view.gd").write_text("func run():pass")
        self.cli("index")
        self.assertNotIn("menu.gd",self.cli("project","map","actor")["details"]["consumers"])

    def test_scenario_checks(self):
        for val,expected in [(1,"passed"),(5,"passed"),(6,"failed"),(True,"failed"),(None,"inconclusive")]:
            row=dict(id="ready",data=dict(match=True,ok=True,proof=dict(count=val)))
            checks,issues=scenario.compare(self.spec,[row])
            self.assertEqual(state({"issues":issues}),expected)
            self.assertEqual(checks,1)
        _,issues=scenario.compare(self.spec,[dict(id="ready",data=dict(match=False,ok=True))])
        self.assertEqual(issues[0]["status"],"inconclusive")

    def test_map_new_script(self):
        self.index()
        (self.src/"new.gd").write_text("func run():pass")
        with self.assertRaises(ValueError):self.cli("project","map","actor")

    def test_validate(self):
        scenario.validate(self.spec)
        for override in [dict(expect={}),dict(frames=-1),dict(action="get_tree().quit"),dict(params={"x":3}),
                         dict(expect={"x":{"min":2,"max":1}}),dict(frames=True)]:
            s={"name":"demo","steps":[dict(self.spec["steps"][0],**override)]}
            with self.assertRaises(ValueError):scenario.validate(s)
        self.spec["steps"]*=2
        with self.assertRaises(ValueError):scenario.validate(self.spec)

    def test_replay(self):
        save(self.root/"test.json",self.spec)
        self.assertTrue(self.cli("scenario","plan","test.json")["metrics"]["plan_only"])
        save(self.root/"run.json",dict(command="scenario run",status="passed",metrics=dict(game_runs=1),
            details=dict(sequence=scenario.sequence(self.spec),rows=[
                dict(id="ready",data=dict(ok=True,match=True,proof=dict(count=5)))])))
        def replay():return self.cli("scenario","replay","test.json","--from-report","run.json")
        self.assertEqual(replay()["metrics"]["game_runs"],0)
        self.spec["steps"][0]["expect"]["proof.count"]=4
        save(self.root/"test.json",self.spec)
        self.assertEqual(state(replay()),"failed")
        self.spec["steps"][0]["frames"]=3
        save(self.root/"test.json",self.spec)
        with self.assertRaises(ValueError):replay()

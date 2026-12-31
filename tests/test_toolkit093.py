import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from modkit.scenario import compile_plan, sequence
from modkit.intelligence import INDEX


class SuiteTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.spec = self.root / "suite.json"
        self.wait = {"wait":{"until":"idle","frames":90}}
        self.step = {"id":"start","do":[{"spawn":{"n":3}},self.wait],"expect":{"proof.alive":3}}
        self.write("a.json", {"name":"motion","steps":[self.step]})
        self.write("b.json", {"name":"menu","steps":[{"id":"start","action":"click","expect":{"ok":True}}]})
        self.write("suite.json", {"name":"small","cases":["a.json","b.json"]})
        self.write(INDEX, dict(files={"a":{},"b":{},"dependency":{},"other":{}},
                   changes=dict(modified=["b"]),edges={"a":["dependency"]},
                   components={"ui":dict(files=["b"],tests=["b.json"]),
                               "game":dict(files=["a"],tests=["a.json"])}))

    def write(self, name, obj):
        f = self.root / name
        f.parent.mkdir(exist_ok=True)
        f.write_text(json.dumps(obj),encoding="utf-8")

    def plan(self, **kw):
        return compile_plan(self.root,self.spec,SimpleNamespace(**kw))

    def test_batch(self):
        plan, paths = self.plan()
        self.assertEqual(paths,["a.json","b.json"])
        self.assertEqual([s["id"] for s in plan["steps"]],["motion_start","menu_start"])
        self.assertEqual(sequence(plan)[0]["params"]["ops"],self.step["do"])
        self.assertEqual(sequence(plan)[1]["action"],"click")

    def test_filter(self):
        self.assertEqual(self.plan(changed=["dependency"])[1],["a.json"])
        self.assertEqual(self.plan(indexed_changes=True)[1],["b.json"])
        self.assertEqual(self.plan(indexed_changes=True,changed=["a"])[1],["a.json","b.json"])
        for f in ["other","unknown"]:
            with self.assertRaises(ValueError):self.plan(changed=[f])

    def test_validation(self):
        for ops in ([],[{}],[{"a":{},"b":{}}],[{"a":1}],[{"wait":{"frames":True}}],
                    [{"wait":{"frames":7201}}],[{"wait":{"frames":1,"until":"unsafe()"}}]):
            self.write("a.json",{"name":"motion","steps":[dict(self.step,do=ops)]})
            with self.assertRaises(ValueError):self.plan()

    def test_reject_duplicate_and_nested(self):
        for cases in (["b.json","b.json"],["suite.json"],[]):
            self.write("suite.json",{"name":"repeat","cases":cases})
            with self.assertRaises(ValueError):self.plan()

    def test_incomplete_shutdown_is_reported(self):
        from modkit.scenario import close_session
        from unittest.mock import patch
        issues=[]
        with patch("modkit.live.send",side_effect=RuntimeError("session has ended")) as send:
            close_session(self.root,self.root,{},None,30,issues)
            send.assert_called_once()
        self.assertEqual(issues[0]["code"],"scenario.shutdown")
        self.assertEqual(issues[0]["status"],"inconclusive")

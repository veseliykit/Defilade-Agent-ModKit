import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from modkit import cli, review
from modkit.core import read, save, result, state


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.manifest=self.root/"checks.json"
        self.report=self.root/".modkit/reports/review-run.json"

    def invoke(self,*args,expected=0):
        with patch("sys.argv",["modkit","review",*args,"--root",str(self.root),"--no-measure"]), \
             patch("builtins.print") as emit:
            code=cli.main()
        emit.assert_called_once()
        data=json.loads(emit.call_args.args[0])
        self.assertEqual(code,expected,data)
        return data

    def test_isolated_failures_and_recall(self):
        save(self.manifest,{"checks":{"no":["asset","validate","a.glb"],
                                     "audit":["optimize","audit","absent.glb"],
                                     "good":["asset","inspect","static.glb"]}})
        path=self.root/"static.glb"
        path.write_bytes((Path(__file__).resolve().parents[1]/"examples/static.glb").read_bytes())
        out=self.invoke("run","checks.json",expected=1)
        self.assertEqual(out["metrics"]["passed"],1)
        self.assertCountEqual(out["metrics"]["attention"],["no","audit"])
        self.assertEqual({i["measurements"]["check"] for i in out["issues"]},{"no","audit"})
        data=read(self.report)["details"]
        self.assertEqual(len(data["checks"]),3)
        path.unlink()
        self.assertTrue(self.invoke("show","good")["metrics"]["saved"])
        self.assertEqual(self.invoke("show","no",expected=1)["code"],"input.missing")
        self.invoke("show","unknown",expected=1)
        save(self.manifest,{"checks":{"other":["project","inspect"]}})
        self.invoke("show","good",expected=1)

    def test_preflight_all_before_execution(self):
        cases=[["build"],["blender","batch","x.json"],["project","init","--mod","mods/x"],
               ["review","run","checks.json"],["asset","validate","../x.glb"],
               ["asset","inspect","x.glb","--root","elsewhere"],["asset","inspect","x.glb","--help"],
               ["asset","inspect","x.glb","--profile","../abc"],["voice","build","s.json"],
               ["asset","validate",".modkit/reports/review-run.json"],["context","changes","extra"],
               ["animation","validate","h.glb","--profile"]]
        for argv in cases:
            with self.subTest(argv=argv),patch("modkit.cli.execute") as run:
                save(self.manifest,{"checks":{"first":["project","inspect"],"other":argv}})
                with self.assertRaises(ValueError):
                    review.process(self.root,cli.parse(["review","run","checks.json"]))
                run.assert_not_called()

    def test_duplicate_jobs_one_run(self):
        save(self.manifest,{"checks":{"a":["asset","inspect","a.glb"],"b":["asset","inspect","a.glb"]}})
        args=cli.parse(["review","run","checks.json"])
        with patch("modkit.cli.execute",return_value=result()) as run:
            r=review.process(self.root,args)
            run.assert_called_once()
            self.assertEqual(r["metrics"]["reused"],1)
            self.assertEqual(r["metrics"]["passed"],2)
            review.process(self.root,args)
            self.assertEqual(run.call_count,2)

    def test_dry_run_does_not_write(self):
        save(self.manifest,{"checks":{"one":["project","validate","--changed-only"]}})
        m=self.invoke("run","checks.json","--dry-run")["metrics"]
        self.assertEqual(m,{"checks":1,"dry_run":True})
        self.assertFalse((self.root/".modkit").exists())

    def test_schema(self):
        for checks in [{},{"bad key":["project","inspect"]},{"x":"project inspect"},
                       {str(i):["project","inspect"] for i in range(33)}]:
            with self.assertRaises(ValueError):review.plan(self.root,{"checks":checks})

    def test_unavailable_is_not_a_pass(self):
        save(self.manifest,{"checks":{"one":["project","inspect"]}})
        with patch("modkit.cli.execute",side_effect=OSError()):
            r=review.process(self.root,cli.parse(["review","run","checks.json"]))
        self.assertEqual(state(r),"inconclusive")
        self.assertEqual(r["metrics"]["passed"],0)

    def test_truncation_preserves_all_issues_locally(self):
        save(self.manifest,{"checks":{str(i):["asset","inspect",str(i)+".glb"] for i in range(7)}})
        out=self.invoke("run","checks.json",expected=1)
        self.assertEqual(len(out["issues"]),4)
        self.assertEqual(out["count"],7)
        self.assertEqual(len(read(self.report)["issues"]),7)

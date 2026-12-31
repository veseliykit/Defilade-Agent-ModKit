import copy
import unittest
from modkit import live, perf
from modkit.cli import parse, execute
from modkit.core import state
from pathlib import Path
from tempfile import TemporaryDirectory


def fixture():
    st=dict(engine="4",game="1",bridge="a",fixture="f",sdk="2",hardware=["gpu"])
    p=dict(rounds=1,frames=100,warmup=10,scope="game")
    e=dict(conditions=dict(match=True,scope="game",size=[640,480],camera=dict(fov=75),
                           fixture={"units":3}),proof={"ok":True})
    c=dict(draw_calls=5,rendered=10,primitives=100)
    b=dict(start=e,end=copy.deepcopy(e),us=[1000]*95+[2000]*4+[5000],counters=[c])
    raw=dict(method="forced-draw-v1",sync=True,batches=[b])
    return raw,p,st


class Live(unittest.TestCase):
    @unittest.skipUnless(hasattr(live.subprocess, "STARTUPINFO"), "Windows launcher")
    def test_driver_is_opt_in(self):
        from unittest.mock import patch
        with patch.object(live.subprocess, "Popen") as run:
            live.launch(Path("preview"))
            args = run.call_args.args[0]
            self.assertEqual(args[args.index("--audio-driver")+1], "Dummy")
            live.launch(Path("preview"), audio=True)
            self.assertNotIn("--audio-driver", run.call_args.args[0])
            self.assertNotIn("Dummy", run.call_args.args[0])

    def test_exited_scenario_does_not_wait_or_prune(self):
        from unittest.mock import Mock, patch
        from modkit import scenario
        with TemporaryDirectory() as d:
            root=Path(d)
            proc=Mock(returncode=1)
            proc.poll.return_value=1
            issues=[]
            state={"expires":9999999999}
            with patch.object(live,"send") as send:
                scenario.close_session(root,root,state,root/"session.json",30,issues,proc)
                send.assert_not_called()
            self.assertLess(state["expires"],9999999999)
            self.assertTrue(issues)
            self.assertFalse((root/"ended.json").exists())

    def test_stats(self):
        r=perf.summarize(*fixture())
        self.assertEqual(r["summary"]["p95_ms"],1)
        self.assertEqual(r["summary"]["p99_ms"],2)
        self.assertAlmostEqual(r["summary"]["fps"],100000/108,places=3)
        self.assertEqual(perf.compare(r,r)["metrics"]["fps"]["percent"],0)

    def test_protocol(self):
        a=perf.summarize(*fixture())
        for field in ("fixture","hardware","game","conditions","settings","sync","bridge"):
            b=copy.deepcopy(a)
            b["protocol"][field]=None
            self.assertEqual(state(perf.compare(a,b)),"inconclusive")

    def test_bad_evidence(self):
        for mutate in [lambda b:b["us"].pop(),lambda b:b["us"].append(0),
                       lambda b:b["end"]["conditions"].update(camera={}),
                       lambda b:b["end"]["proof"].clear(),lambda b:b["counters"].clear(),
                       lambda b:b["counters"][0].update(draw_calls=0)]:
            data=fixture()
            mutate(data[0]["batches"][0])
            with self.assertRaises(ValueError):
                perf.summarize(*data)

    def test_response(self):
        r=dict(nonce="a",seq=3,op="tree",online=False,isolated=True,data={})
        self.assertEqual(live.check_response(r,"a",3,"tree"),{})
        for change in (dict(seq=1),dict(nonce="b"),dict(op="stop"),dict(online=True),dict(isolated=False)):
            with self.assertRaises(ValueError):
                live.check_response(dict(r,**change),"a",3,"tree")

    def test_diff(self):
        a=dict(scope="model",truncated=False,tree=[dict(path="0",visible=False),dict(path="0/0")])
        b=dict(scope="model",truncated=True,tree=[dict(path="0",visible=True)])
        r=perf.diff(a,b)
        self.assertEqual(state(r),"warning")
        self.assertEqual(r["metrics"],dict(added=0,changed=1,removed=1))

    def test_event_overflow(self):
        r=perf.analyze(dict(events=[[1,"tick",""]],dropped=2,elapsed_us=1))
        self.assertEqual(state(r),"warning")
        self.assertEqual(r["metrics"]["by_type"],{"tick":1})

    def test_dry(self):
        with TemporaryDirectory() as t:
            for cmd in ("session status","runtime capture","runtime properties 0/1","trace start",
                        "benchmark baseline","profile sample","runtime load static.glb"):
                root=Path(__file__).resolve().parents[1]/"examples" if "load" in cmd else Path(t)
                r=execute(parse([*cmd.split(),"--root",str(root),"--dry-run"]))
                self.assertEqual(r["metrics"]["game_runs"],0)
            for cmd in ("runtime snapshot --name ../bad","runtime properties 0/../1",
                        "profile sample --rounds 0","benchmark baseline --frames 1"):
                with self.assertRaises(ValueError):
                    execute(parse([*cmd.split(),"--root",t,"--dry-run"]))
            self.assertFalse(list(Path(t).iterdir()))

    def test_only_closed_sessions(self):
        from modkit.core import save
        import os
        with TemporaryDirectory() as t:
            out=Path(t)
            state=out/"session.json"
            for letter in "abc":
                key=letter*32
                b=out/("s-"+key)/"mods"/"modkit_preview"
                save(b/"request.json",dict(nonce=key))
                save(b/"mod.json",dict(id="modkit_preview"))
                save(b/"ready.json",dict(nonce=key if letter!="b" else "wrong"))
                if letter!="c":
                    save(b/"ended.json",dict(closed=True))
                    os.utime(b/"ended.json",(100000,100000))
            save(state,dict(key="a"*32))
            self.assertEqual(live.cleanup(out,state,True)["metrics"]["closed"],1)
            self.assertTrue(state.exists())
            r=live.cleanup(out,state,False)
            self.assertEqual(r["metrics"]["skipped"],2)
            self.assertFalse(state.exists())
            self.assertEqual(sorted(f.name for f in out.iterdir()),["s-"+"b"*32,"s-"+"c"*32])

    def test_stale_pair(self):
        from modkit.core import save
        with TemporaryDirectory() as t:
            save(Path(t)/".modkit/godot/live/baseline-pending-default.json",dict(pending=True))
            with self.assertRaisesRegex(ValueError,"incomplete comparison"):
                execute(parse(["benchmark","compare","--root",t]))

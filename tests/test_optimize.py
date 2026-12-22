import unittest
from pathlib import Path
from types import SimpleNamespace
from modkit import optimize
from modkit.cli import parse,execute
from modkit.core import state


class Optimize(unittest.TestCase):
    def test_budget(self):
        base=Path(__file__).resolve().parents[1]/"examples"
        r=execute(parse(["optimize","audit","static.glb","--root",str(base),"--copies","5","--budget","1"]))
        self.assertEqual(state(r),"failed")
        self.assertEqual(r["metrics"]["total"],5*r["metrics"]["triangles"])
        self.assertEqual(r["issues"][0]["code"],"optimize.budget")

    def test_shared_mesh(self):
        r=optimize.census({"nodes":[{"mesh":0},{"mesh":0}],"meshes":[{"primitives":[{"indices":0}]}],
                           "accessors":[{"count":24}]})
        self.assertEqual(sum(m["triangles"] for m in r),16)
        with self.assertRaises(ValueError):
            optimize.census({"nodes":[{"mesh":-1}],"meshes":[]})

    def test_ineligible(self):
        for d in [dict(skins=[{}]),dict(animations=[{}]),dict(cameras=[{}]),
                  dict(materials=[{"alphaMode":"BLEND"}]),dict(meshes=[{"primitives":[dict(targets=[{}])]}])]:
            with self.assertRaises(ValueError):
                optimize.guard({"scenes":[{}],"nodes":[{}],"meshes":[{"primitives":[{}]}],**d})

    def test_levels(self):
        args=SimpleNamespace(ratios="0.6,0.3",distances="20,50",minimum=100,objects=None)
        rows=[dict(name="Beam",triangles=120),dict(name="Pin",triangles=16)]
        self.assertEqual(optimize.levels(args,rows)[0],["Beam"])
        for bad in (dict(ratios="0.3,0.5"),dict(objects="Beam,Beam"),dict(distances="60,60"),
                    dict(objects="Gone"),dict(ratios="nan,0.2"),dict(distances="0,10")):
            with self.assertRaises(ValueError):
                optimize.levels(SimpleNamespace(**{**vars(args),**bad}),rows)

    def test_static_only(self):
        base=Path(__file__).resolve().parents[1]/"examples"
        with self.assertRaises(ValueError):
            execute(parse(["optimize","trial","contact.glb","--root",str(base),"--dry-run"]))
        with self.assertRaises(ValueError):
            execute(parse(["optimize","trial","static.glb","--root",str(base),"--copies","10000","--dry-run"]))

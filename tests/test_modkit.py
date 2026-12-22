"""Black-box CLI checks on disposable project copies."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
import zipfile

HERE = Path(__file__).resolve().parents[1]
WITH_BLENDER = unittest.skipUnless(shutil.which(os.getenv("MODKIT_BLENDER","blender")), "Blender unavailable")
WITH_AUDIO = unittest.skipUnless(shutil.which(os.getenv("MODKIT_FFMPEG","ffmpeg")), "FFmpeg unavailable")


def load(p):
    return json.loads(p.read_bytes())


def change(path, **fields):
    path.write_text(json.dumps({**load(path), **fields}), encoding="utf-8")


class CLI(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"space test"
        shutil.copytree(HERE/"examples", self.root, ignore=shutil.ignore_patterns(".modkit"))
        self.mod = self.root/"mods/lab_unit"
        self.cfg = self.root/"modkit.json"
        self.manifest = self.mod/"mod.json"
        self.voice = self.root/"voice.json"
        self.takes = self.root/"takes"
        self.out = self.root/".modkit"
        self.model = "mods/lab_unit/table.glb"
        self.asset = self.mod/"table.glb"

    def cli(self, *args, exit=0, code=None, env=None):
        proc = subprocess.run([sys.executable, "-B", "-m", "modkit", "--root", str(self.root), *args, "--json"],
                              cwd=HERE, capture_output=True, timeout=180, env={**os.environ, "MODKIT_TOKEN_MODE":"bytes", **(env or {})})
        self.assertEqual(proc.stderr, b"")
        self.assertEqual(proc.returncode, exit, proc.stdout[:900])
        self.assertEqual(len(proc.stdout.splitlines()), 1)
        data = json.loads(proc.stdout)
        self.assertEqual(data["exit"], exit)
        self.assertEqual(data["schema"], "1.0")
        self.assertIn(data["status"], ("passed","failed","warning","skipped","inconclusive"))
        self.assertLessEqual(len(data["issues"]), 4)
        for row in data["issues"]:
            self.assertEqual(set(row), set("status code file object rule expected observed measurements action".split()))
        if code:
            self.assertIn(code, [i["code"] for i in data["issues"]], data)
        return data

    def rules(self, **kw):
        (self.root/"test.json").write_text(json.dumps(kw))
        return ["--profile","test.json"]

    def simple(self):
        change(self.cfg, profiles={"rotor":{}})

    def test_usage_and_inspect(self):
        self.cli("bogus",exit=2,code="cli.arguments")
        self.cli("asset","inspect","absent.glb",exit=1,code="input.missing")
        r = self.cli("project","inspect","--report")
        self.assertEqual(r["metrics"]["units"],1)
        self.assertEqual(len(load(Path(r["report"]))["details"]["hashes"]),3)
        self.assertFalse((self.out/"index.json").exists())
        self.cli("doctor",env={"MODKIT_BLENDER":"nonexistent_blender"},exit=3,code="optional.blender")

    def test_init(self):
        self.cfg.unlink()
        self.cli("project","init","--mod","mods/lab_unit","--dry-run")
        self.assertFalse(self.cfg.exists())
        self.cli("project","init","--mod","mods/lab_unit")
        self.assertEqual(len(load(self.cfg)["files"]),3)
        self.cli("project","init","--mod","mods/lab_unit",exit=1)

    def test_valid(self):
        r = self.cli("asset","validate",self.model,*self.rules(max_triangles=36, uv=True))
        self.assertEqual(r["metrics"]["triangles"],36)
        self.assertEqual([f.name for f in self.out.iterdir()],["metrics.jsonl"])

    def test_metadata(self):
        r = self.cli("animation","inspect",self.model,"--report")
        self.assertEqual(load(Path(r["report"]))["details"]["targets"],["Rotor"])

    def test_missing_object(self):
        self.cli("asset","validate",self.model,*self.rules(required=["Missing"]),exit=1,code="object.required")

    def test_missing_texture(self):
        self.cli("asset","validate",self.model,*self.rules(textures=True),exit=1,code="texture.missing")

    def test_wrong_target(self):
        self.cli("animation","validate",self.model,*self.rules(targets=["Stand"]),exit=1,code="animation.target")

    def test_budget_and_structure(self):
        self.cli("asset","validate",self.model,*self.rules(max_triangles=35, parents={"Rotor":"Stop"}),
                 exit=1,code="object.parent")
        self.asset.write_bytes(self.asset.read_bytes()[:-1])
        self.cli("asset","validate",self.model,exit=1,code="glb.invalid")

    def test_absence_inconclusive(self):
        self.cli("asset","validate",self.model,*self.rules(khronos=True),
                 exit=3,code="tool.khronos",env={"MODKIT_NODE":"missing_node"})
        self.cli("animation","validate",self.model,exit=3,code="tool.blender",
                 env={"MODKIT_BLENDER":"missing_blender"})

    @WITH_BLENDER
    def test_motion_and_loop(self):
        before = self.asset.read_bytes()
        r = self.cli("animation","validate",self.model,"--profile","rotor","--report")
        self.assertEqual(r["metrics"]["samples"],5)
        self.assertEqual(r["metrics"]["moving"],1)
        self.assertAlmostEqual(r["metrics"]["loop_gap"],0)
        self.assertEqual(before,self.asset.read_bytes())
        r = self.cli("animation","validate","drift.glb","--profile","rotor",exit=1,code="animation.drift")
        self.assertIn("animation.loop",[e["code"] for e in r["issues"]])

    @WITH_BLENDER
    def test_known_collision(self):
        r = self.cli("animation","validate","contact.glb","--profile","rotor",exit=1,code="attachment.collision")
        self.assertEqual(r["issues"][0]["measurements"]["frame"],15)

    @WITH_BLENDER
    def test_allowed_contact(self):
        pair = dict(a="Rotor", b="Stop", allow_contact=True)
        self.cli("animation","validate","contact.glb",*self.rules(pairs=[pair],samples=5))

    @WITH_BLENDER
    def test_seating_and_mount(self):
        r = self.cli("animation","validate",self.model,*self.rules(
            mounts=[dict(object="Rotor",base="Stand",offset=[0,0,1.4],tolerance=.01)],
            pairs=[dict(a="Stand",b="Rotor",max_gap=.01)]),exit=1,code="attachment.offset")
        self.assertIn("attachment.gap",[e["code"] for e in r["issues"]])

    @WITH_BLENDER
    def test_prepare_animated(self):
        self.cli("asset","prepare","static.glb","--profile","bake.json","--dry-run")
        self.assertFalse(self.out.exists())
        r = self.cli("asset","prepare","static.glb","--profile","bake.json")
        self.assertTrue(Path(r["metrics"]["output"]).is_file())
        self.assertEqual(r["metrics"]["targets"],1)

    @WITH_BLENDER
    def test_wheel(self):
        recipe = dict(object="Rotor",axis="Y",frames=30,turns=1,period_m=3.0)
        r = self.cli("asset","prepare","static.glb",*self.rules(
            bake=[recipe],loop=True,targets=["Rotor"],moving=["Rotor"],travel=True,distances_m=[-.3,2.7]),"--report")
        self.assertAlmostEqual(r["metrics"]["period_m"],3)
        samples = load(Path(r["report"]))["details"]["evaluation"]["distance_frames"]
        self.assertAlmostEqual(samples[0][1],27)
        self.assertAlmostEqual(samples[1][1],27)

    @WITH_BLENDER
    def test_blend_export(self):
        path = self.root/"mesh.blend"
        setup = ("import bpy,sys; bpy.ops.wm.read_factory_settings(use_empty=True); "
                 "bpy.ops.mesh.primitive_cube_add(); "
                 "bpy.context.object.data.materials.append(bpy.data.materials.new('test')); "
                 "bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])")
        subprocess.run([os.environ.get("MODKIT_BLENDER","blender"),"-b","--factory-startup",
                        "--disable-autoexec","--python-exit-code","1","--python-expr",setup,
                        "--",str(path)],check=True,capture_output=True,timeout=90)
        before = path.read_bytes()
        r = self.cli("asset","prepare","mesh.blend",*self.rules(required=["Cube"],geometry=True))
        self.assertEqual(r["metrics"]["triangles"],12)
        self.assertEqual(path.read_bytes(),before)

    def test_static_inspection_and_missing_motion(self):
        self.cli("animation","inspect","static.glb",exit=3,code="animation.empty")
        self.cli("animation","validate","static.glb",exit=1,code="animation.empty")

    def test_unknown_profile_rule(self):
        self.cli("asset","validate",self.model,*self.rules(typo=True),exit=1,code="input.invalid")

    def test_missing_uv(self):
        # Replace the attribute semantic in a private GLB without changing its size.
        raw = self.asset.read_bytes()
        self.assertIn(b"TEXCOORD_0",raw)
        self.asset.write_bytes(raw.replace(b"TEXCOORD_0",b"_UNUSED_00"))
        self.cli("asset","validate",self.model,exit=1,code="geometry.uv")

    def test_missing_take(self):
        (self.takes/"tone_0.wav").unlink()
        r = self.cli("voice","build","voice.json",exit=1,code="voice.missing")
        self.assertEqual(r["metrics"]["ready_slots"],1)
        self.assertEqual([f.name for f in self.out.iterdir()],["metrics.jsonl"])

    def test_duplicate_take(self):
        shutil.copyfile(self.takes/"tone_0.wav",self.takes/"tone_1.wav")
        self.cli("voice","check","voice.json",exit=1,code="voice.duplicate")

    def test_invalid_audio(self):
        f = self.takes/"tone_0.wav"
        f.write_bytes(f.read_bytes()[:-12])
        self.cli("voice","check","voice.json",exit=1,code="voice.invalid")
        with wave.open(str(f),"wb") as w:
            w.setparams((2,2,12000,0,"NONE",""))
            w.writeframes(bytes(8000))
        self.cli("voice","check","voice.json",exit=1,code="voice.format")

    def test_timing_and_name(self):
        rows = load(self.voice)["takes"]
        rows[1].update(start=.15,file="Bad.wav")
        change(self.voice,takes=rows)
        r = self.cli("voice","check","voice.json",exit=1,code="voice.name")
        self.assertIn("voice.overlap",[i["code"] for i in r["issues"]])

    @WITH_AUDIO
    def test_assembly(self):
        self.cli("voice","prepare","voice.json","--dry-run")
        self.assertFalse(self.out.exists())
        self.cli("voice","prepare","voice.json")
        with wave.open(str(self.out/"voice/prepared/tone_0.wav")) as w:
            self.assertEqual(w.getframerate(),48000)
        self.cli("voice","build","voice.json")
        f = self.out/"voice/banks/tones.ogg"
        self.assertTrue(f.read_bytes().startswith(b"OggS"))
        pcm = subprocess.check_output([os.getenv("MODKIT_FFMPEG","ffmpeg"),"-v","error","-i",str(f),
                                       "-f","s16le","-"])
        self.assertAlmostEqual(len(pcm)/96000,.75,delta=.01)

    def test_bad_manifest(self):
        self.simple()
        change(self.manifest,id="Invalid",version="one")
        self.cli("build",exit=1,code="manifest.id")
        self.assertFalse((self.out/"release").exists())

    def test_missing_dependency(self):
        self.simple()
        change(self.manifest,depends=["dep"])
        self.cli("build","--dry-run",exit=1,code="dependency.missing")
        other = self.root/"mods/dep"
        other.mkdir()
        (other/"mod.json").write_text(json.dumps(dict(id="dep",name="dep",version="0.1.0",entry="")))
        self.cli("build","--dry-run")
        change(other/"mod.json",depends=["lab_unit"])
        self.cli("build","--dry-run",exit=1,code="dependency.cycle")

    def test_unsafe_path_and_extra(self):
        self.simple()
        change(self.manifest,entry="../escape.gd")
        (self.mod/".env").write_text("empty")
        r = self.cli("build",exit=1,code="manifest.path")
        self.assertIn("file.excluded",[e["code"] for e in r["issues"]])

    def test_missing_edge(self):
        self.simple()
        change(self.cfg,dependencies={"main.gd":["missing.png"]})
        self.cli("build","--dry-run",exit=1,code="asset.reference")

    def test_determinism(self):
        self.simple()
        self.cli("build","--dry-run")
        self.assertFalse(self.out.exists())
        a = self.cli("build")["metrics"]
        os.utime(self.asset,(1000000000,1000000000))
        b = self.cli("build")["metrics"]
        self.assertEqual(a["sha256"],b["sha256"])
        path = Path(a["archive"])
        with zipfile.ZipFile(path) as z:
            self.assertEqual(z.namelist(), sorted("mods/lab_unit/"+n for n in load(self.cfg)["files"]))
        self.cli("verify")
        path.write_bytes(path.read_bytes()[:-18])
        self.cli("verify",exit=1,code="archive.integrity")

    def test_incremental(self):
        self.simple()
        self.cli("project","validate")
        warm = self.cli("project","validate","--changed-only","--trust-stat")
        self.assertEqual(warm["metrics"]["reused"],1)
        self.assertEqual(warm["metrics"]["hash_reuse"],3)
        self.asset.write_bytes((self.root/"contact.glb").read_bytes())
        r = self.cli("project","validate","--changed-only")["metrics"]
        self.assertEqual((r["changed"],r["processed"],r["affected"]),(1,1,2))
        change(self.cfg,profiles={"rotor":{"required":["missing"]}})
        self.cli("project","validate","--changed-only",exit=1,code="object.required")

    def test_bad_asset_blocks_release(self):
        self.simple()
        self.asset.write_bytes(b"not-a-glb")
        self.cli("build",exit=1,code="glb.invalid")
        self.assertFalse((self.out/"release").exists())

    @WITH_AUDIO
    def test_silence_blocks_bank(self):
        with wave.open(str(self.takes/"tone_0.wav"),"wb") as w:
            w.setparams((1,2,44100,0,"NONE",""))
            w.writeframes(bytes(17640))
        self.cli("voice","build","voice.json",exit=1,code="voice.silent")
        self.assertFalse((self.out/"voice/banks").exists())

    def test_empty_files_block_release(self):
        self.simple()
        (self.mod/"main.gd").write_bytes(b"")
        self.cli("build",exit=1,code="file.empty")

    def test_stale_source(self):
        self.simple()
        self.cli("project","validate")
        change(self.root/"bake.json",samples=21)
        for _ in range(2):
            self.cli("project","validate","--changed-only",exit=3,code="generated.stale")


if __name__ == "__main__":
    unittest.main()

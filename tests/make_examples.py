"""Run with Blender in background mode. All meshes and tones are synthetic."""
from pathlib import Path
import json
import math
import struct
import wave
import bpy

root = Path(__file__).resolve().parents[1] / "examples"
root.mkdir(exist_ok=True)
mod = root / "mods" / "lab_unit"
mod.mkdir(parents=True, exist_ok=True)


def write(name, data):
    (root/name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def cube(name, location, scale, color):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mat = bpy.data.materials.new(name + " paint")
    mat.diffuse_color = (*color, 1)
    o.data.materials.append(mat)
    return o


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start, scene.frame_end, scene.render.fps = 0, 30, 30
base = cube("Stand", (0, 0, 0), (1, 1, .5), (.08, .11, .13))
arm = cube("Rotor", (0, 0, .5), (3, .18, .2), (.15, .41, .68))
post = cube("Stop", (2.1, 0, .5), (.2, .3, .5), (.9, .45, .05))
arm.parent = base


def export(path):
    scene.frame_set(0)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB",
                              export_animations=True, export_animation_mode="SCENE",
                              export_anim_scene_split_object=False, export_frame_range=True,
                              export_force_sampling=True, export_extras=True)


def animate(obj, field, values):
    for frame, value in zip([0, 15, 30], values):
        setattr(obj, field, value)
        obj.keyframe_insert(data_path=field, frame=frame)


export(root/"static.glb")
animate(arm, "rotation_euler", [(0, 0, a) for a in [-1, 0, -1]])
export(mod/"table.glb")
post.location.x = 1.37
export(root/"contact.glb")
post.location.x = 2.1
animate(post, "location", [(2.1, 0, .5), (2.1, .2, .5), (2.1, .1, .5)])
export(root/"drift.glb")
write("mods/lab_unit/mod.json", {"id":"lab_unit", "name":"Rotary fixture", "version":"1.0.0",
                                  "entry":"main.gd", "depends":[]})
(mod/"main.gd").write_text('extends RefCounted\n\nconst MODEL = "table.glb"\n', encoding="utf-8")
policy = dict(required=["Stand","Rotor","Stop"], fixed=["Stand","Stop"], moving=["Rotor"],
              targets=["Rotor"], parents={"Rotor":"Stand"}, roles={"swivel":"Rotor"},
              pairs=[dict(a="Rotor", b="Stop", min_gap=0.1)],
              mounts=[dict(object="Rotor", base="Stand", offset=[0,0,.5], tolerance=.001)],
              loop=True, max_triangles=48, samples=5)
write("rotor.json", policy)
write("bake.json", dict(policy, bake=[dict(object="Rotor", frames=30, axis="Z", sweep_deg=55)]))
write("modkit.json", dict(adapter="defiladese", mod="mods/lab_unit", files=["mod.json","main.gd","table.glb"],
                          profiles={"rotor":policy}, assets={"table.glb":"rotor"},
                          dependencies={"main.gd":["table.glb"]}, generated={"table.glb":["static.glb","bake.json"]},
                          units={"lab_unit":["table.glb"]}, factions={"demo":["lab_unit"]}))
(root/"takes").mkdir(exist_ok=True)
rows = []
for k, freq in enumerate((330, 490)):
    name = "tone_" + str(k) + ".wav"
    with wave.open(str(root/"takes"/name), "wb") as w:
        w.setparams((1,2,44100,0,"NONE",""))
        w.writeframes(b"".join(struct.pack("<h", int(3100*math.sin(2*math.pi*freq*i/44100)))
                                for i in range(8820)))
    rows.append(dict(file=name, bank="tones.ogg", start=k*.4, duration=.35))
write("voice.json", dict(root="takes", takes=rows, rate=48000, channels=1, inputs=[44100,48000]))

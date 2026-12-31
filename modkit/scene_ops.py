"""Blender background worker. Recipes contain data and never executable commands."""
import json
import math
from pathlib import Path
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0,str(Path(__file__).parent))
from worker import bake


def require(value,msg):
    if not value:
        raise ValueError(msg)


def open_scene(path,fps):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if path.lower().endswith(".blend"):
        op = bpy.ops.wm.open_mainfile(filepath=path,load_ui=False,use_scripts=False)
    else:
        bpy.context.scene.render.fps = fps
        op = bpy.ops.import_scene.gltf(filepath=path,merge_vertices=False,disable_bone_shape=True)
    require("FINISHED" in op,"cannot open scene")
    scene = bpy.context.scene
    if path.lower().endswith(".glb"):
        ranges = [a.frame_range for a in bpy.data.actions]
        scene.frame_start = math.floor(min((r[0] for r in ranges),default=0))
        scene.frame_end = math.ceil(max((r[1] for r in ranges),default=0))
    scene.frame_set(scene.frame_start)
    bpy.context.view_layer.update()
    return scene


def find(scene,name):
    o = scene.objects.get(name)
    require(o is not None,"missing object "+name)
    return o


def new_name(o,name):
    require(not bpy.data.objects.get(name),"duplicate object "+name)
    o.name = name
    require(o.name==name,"object name was changed by Blender")


def rigid(o):
    require(o.type in ("MESH","EMPTY") and not o.constraints and not o.animation_data
            and not o.library and o.parent_type=="OBJECT" and
            (o.type=="EMPTY" or not (o.vertex_groups or o.data.shape_keys or o.modifiers)),
            "edit requires a local, unconstrained rigid object without modifiers or vertex groups")


def edit(scene,s):
    op = s["op"]
    name = s["object"]
    bpy.context.view_layer.update()
    if op=="append":
        old = set(scene.objects)
        conflict = bpy.data.objects.get(name)
        if conflict:
            conflict.name = "ModKit temporary source"
        require("FINISHED" in bpy.ops.import_scene.gltf(filepath=s["file"],merge_vertices=False,disable_bone_shape=True),
                "failed to append GLB")
        created = set(scene.objects)-old
        try:
            src = next((o for o in created if o.name==name),None)
            require(src is not None and src.type=="MESH","expected a unique mesh name in the appended GLB")
            rigid(src)
            obj = src.copy()
            obj.data = src.data.copy()
            world = src.matrix_world.copy()
            obj.parent = None
            obj.matrix_world = world
            scene.collection.objects.link(obj)
        finally:
            for o in created:
                bpy.data.objects.remove(o,do_unlink=True)
            if conflict:
                conflict.name = name
        if obj.name!=s["name"]:
            new_name(obj,s["name"])
        return
    o = find(scene,name)
    if op=="socket":
        require(not bpy.data.objects.get(s["name"]),"duplicate socket name")
        base = o
        o = bpy.data.objects.new(s["name"],None)
        scene.collection.objects.link(o)
        o.empty_display_type = "ARROWS"
        o.empty_display_size = 0.1
    else:
        rigid(o)
    if op=="rename":
        new_name(o,s["name"])
    elif op=="duplicate":
        copy = o.copy()
        if o.data:
            copy.data = o.data.copy()
        scene.collection.objects.link(copy)
        if copy.name!=s["name"]:
            new_name(copy,s["name"])
    elif op in ("attach","socket","transform"):
        if op!="transform":
            if op=="attach":
                base = find(scene,s["base"])
            require(base!=o and base not in o.children_recursive,"attachment cycle")
            o.parent = base
            o.matrix_parent_inverse = Matrix.Identity(4)
            o.location = s["offset"]
        if "location" in s:
            o.location = s["location"]
        if "rotation_deg" in s:
            o.rotation_mode = "XYZ"
            o.rotation_euler = tuple(map(math.radians,s["rotation_deg"]))
        if "scale" in s:
            o.scale = s["scale"]
    elif op=="pivot":
        require(o.type=="MESH","pivot requires a mesh")
        offset = Vector(s["offset"])
        o.data = o.data.copy()
        o.data.transform(Matrix.Translation(-offset))
        o.matrix_basis = o.matrix_basis @ Matrix.Translation(offset)
        for child in o.children:
            child.matrix_parent_inverse = Matrix.Translation(-offset) @ child.matrix_parent_inverse
    elif op=="material":
        slot = s.get("slot",0)
        require(o.type=="MESH" and slot<len(o.material_slots),"missing material slot")
        mat = o.material_slots[slot].material
        require(mat and mat.node_tree,"material must have nodes")
        mat = mat.copy()
        shaders = [node for node in mat.node_tree.nodes if node.type=="BSDF_PRINCIPLED"]
        require(len(shaders)==1,"expected one Principled BSDF")
        for field,label in (("color","Base Color"),("roughness","Roughness"),("metallic","Metallic")):
            if field in s:
                socket = shaders[0].inputs[label]
                require(not socket.is_linked,"refusing to disconnect "+label)
                if field=="color":
                    socket.default_value = (*s[field],socket.default_value[3])
                else:
                    socket.default_value = s[field]
        o.data = o.data.copy()
        o.material_slots[slot].material = mat
    elif op=="decimate":
        require(o.type=="MESH","decimate requires a mesh")
        o.data = o.data.copy()
        start = len(o.data.loop_triangles)
        mod = o.modifiers.new(name="ModKit reduce",type="DECIMATE")
        mod.ratio = s["ratio"]
        mod.use_collapse_triangulate = True
        with bpy.context.temp_override(object=o,active_object=o):
            require("FINISHED" in bpy.ops.object.modifier_apply(modifier=mod.name),"decimation failed")
        require(0<len(o.data.loop_triangles)<start,"no usable triangle reduction")


def values(items):
    return [round(float(x),6) for x in items]


def geometry(scene,focus=None):
    if focus:
        require(find(scene,focus).type=="MESH","focus must be a mesh")
    deps = bpy.context.evaluated_depsgraph_get()
    rows,lo,hi = {},None,None
    for ob in scene.objects:
        o = ob.evaluated_get(deps)
        if focus and focus!=o.name:
            continue
        row = dict(type=o.type,parent=o.parent.name if o.parent else None,
                   origin=values(o.matrix_world.translation),scale=values(o.scale),
                   local=values(o.location))
        rows[o.name] = row
        if o.type=="ARMATURE":
            row["bones"] = [b.name for b in o.data.bones]
        if o.type!="MESH":
            continue
        m = o.data
        require(len(m.vertices)>0,"empty mesh "+o.name)
        xyz = np.empty(len(m.vertices)*3,np.float32)
        m.vertices.foreach_get("co",xyz)
        mat = np.array(o.matrix_world)
        xyz = xyz.reshape(-1,3) @ mat[:3,:3].T + mat[:3,3]
        require(np.isfinite(xyz).all(),"nonfinite geometry "+o.name)
        a,b = xyz.min(axis=0),xyz.max(axis=0)
        lo = a if lo is None else np.minimum(lo,a)
        hi = b if hi is None else np.maximum(hi,b)
        row.update(vertices=len(m.vertices),triangles=len(m.loop_triangles),
                   uv=[v.name for v in m.uv_layers],materials=[s.name for s in o.material_slots],
                   bounds=[values(a),values(b)],dimensions=values(b-a))
    require(lo is not None,"no visible geometry selected")
    return rows,(lo,hi)


def export(scene,j,out):
    if "glb" in j["exports"]:
        op = bpy.ops.export_scene.gltf(filepath=str(out/"model.glb"),export_format="GLB",
                export_yup=True,export_animations=True,export_animation_mode="SCENE",
                export_anim_scene_split_object=False,export_frame_range=True,
                export_force_sampling=True,export_extras=True,export_skins=True,
                export_cameras=False,export_lights=False)
        require("FINISHED" in op,"GLB export failed")
    if "blend" in j["exports"]:
        require(not bpy.data.libraries,"linked libraries must be made local before saving")
        for image in bpy.data.images:
            if image.source=="FILE" and image.users and not image.packed_file:
                require(image.has_data,"missing texture "+image.name)
                image.pack()
        op = bpy.ops.wm.save_as_mainfile(filepath=str(out/"model.blend"),copy=True,relative_remap=False)
        require("FINISHED" in op,"blend save failed")


ANGLES = {"hero":(1.05,-1.45,.75),"front":(0,-1,0),"right":(1,0,0),
          "back":(0,1,0),"top":(0,0,1),"left":(-1,0,0),"rear":(-1,1.3,.8)}


def studio(scene,j,center,extent):
    for o in scene.objects:
        if o.type=="LIGHT" or (j["object"] and o.type!="ARMATURE" and o.name!=j["object"]):
            o.hide_render = True
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = j["samples"]
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 3
    scene.cycles.seed = 17
    scene.render.resolution_x = scene.render.resolution_y = j["size"]
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.use_compositing = scene.render.use_sequencer = False
    scene.render.use_border = False
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    scene.world = bpy.data.worlds.new("Review world")
    scene.world.color = (.135,.16,.21)
    if j["style"]=="clay":
        clay = bpy.data.materials.new("Review clay")
        clay.diffuse_color = (.57,.62,.68,1)
        bpy.context.view_layer.material_override = clay
    for i,(direction,power,tint) in enumerate((
            ((-2,-3,4),460,(1,.89,.73)), ((4,-1,2),195,(.68,.8,1)), ((0,3,3),510,(1,.94,.79)))):
        light = bpy.data.lights.new("Softbox",type="AREA")
        light.shape = "DISK"
        light.size = extent*(2.5 if i!=2 else 1.4)
        light.energy = power*extent**2
        light.color = tint
        lamp = bpy.data.objects.new("Softbox",light)
        scene.collection.objects.link(lamp)
        lamp.location = center+Vector(direction)*extent*.64
        lamp.rotation_euler = (center-lamp.location).to_track_quat("-Z","Y").to_euler()
    data = bpy.data.cameras.new("Review")
    data.type = "ORTHO"
    data.clip_start = extent*.001
    data.clip_end = extent*20
    scene.camera = bpy.data.objects.new("Review",data)
    scene.collection.objects.link(scene.camera)
    return scene.camera


def render(scene,j,out,box,frames,prefix):
    a,b = box
    center = Vector((a+b)*.5)
    extent = max(.01,float(max(b-a)))
    cam = studio(scene,j,center,extent)
    corners = [Vector((x,y,z))-center for x in (a[0],b[0]) for y in (a[1],b[1]) for z in (a[2],b[2])]
    files = []
    for frame in frames:
        scene.frame_set(frame)
        for view in j["views"]:
            direction = Vector(ANGLES[view]).normalized()
            cam.location = center+direction*(extent*4)
            rot = (-direction).to_track_quat("-Z","Y")
            cam.rotation_euler = rot.to_euler()
            width = max(max(abs(x) for x in (rot.inverted() @ pt)[:2]) for pt in corners)*2
            cam.data.ortho_scale = max(width,extent*.05)*1.12
            scene.camera = cam
            path = out/(prefix+view+"_"+str(frame)+".png")
            # render.filepath interprets braces and # in literal parent paths.
            # Save the finished frame to the precise path through the image API.
            scene.render.filepath = "//preview.png"
            require("FINISHED" in bpy.ops.render.render(write_still=False),"preview failed")
            bpy.data.images["Render Result"].save_render(filepath=str(path), scene=scene)
            files.append(path)
    return files


def sheet(out,files,j,compare,m):
    side = j["size"]
    count = len(files)
    cols = (3 if compare else min(4,len(j["views"])))
    if not compare and count==4:
        cols = 2
    rows = count//2 if compare else math.ceil(count/cols)
    pad = max(3,side//96)
    canvas = np.full((rows*(side+pad)+pad,cols*(side+pad)+pad,4),.034,dtype=np.float32)
    canvas[:,:,3] = 1

    def pixels(path):
        image = bpy.data.images.load(str(path),check_existing=False)
        try:
            require(tuple(image.size)==(side,side),"unexpected preview dimensions")
            data = np.empty(side*side*4,dtype=np.float32)
            image.pixels.foreach_get(data)
            return data.reshape(side,side,4)
        finally:
            bpy.data.images.remove(image)

    def put(row,col,data):
        y = pad+(rows-row-1)*(side+pad)
        x = pad+col*(side+pad)
        canvas[y:y+side,x:x+side] = data
    changes = []
    if compare:
        for i in range(rows):
            a,b = pixels(files[i]),pixels(files[i+rows])
            delta = np.max(np.abs(a[:,:,:3]-b[:,:,:3]),axis=2)
            changes.append(float((delta>.035).mean()))
            heat = np.ones_like(a)
            heat[:,:,:3] = np.clip(delta[:,:,None]*np.array([6,1.3,.24]),0,1)
            put(i,0,a)
            put(i,1,b)
            put(i,2,heat)
        m["changed_fraction"] = round(max(changes),7)
    else:
        for i,path in enumerate(files):
            put(i//cols,i%cols,pixels(path))
    image = bpy.data.images.new("Review sheet",width=canvas.shape[1],height=canvas.shape[0],
                                alpha=False,float_buffer=False)
    image.pixels.foreach_set(canvas.flatten())
    image.filepath_raw = str(out/"sheet.png")
    image.file_format = "PNG"
    image.save()
    return changes


def bounds_at(scene,frames,focus):
    result = []
    for frame in frames:
        scene.frame_set(frame)
        result.append(geometry(scene,focus)[1])
    return np.min([x[0] for x in result],axis=0),np.max([x[1] for x in result],axis=0)


def run(job):
    start = time.perf_counter()
    out = Path(job["folder"])
    p = job["profile"]
    fps = p.get("fps",30)
    scene = open_scene(job["source"],fps)
    before,_ = geometry(scene)
    for i,step in enumerate(job["steps"]):
        try:
            edit(scene,step)
        except Exception as exc:
            raise ValueError(f"Step {i+1} ({step['op']}): {exc}") from exc
    if p.get("bake"):
        bake(scene,{o.name:o for o in scene.objects},p["bake"],fps)
    scene.frame_set(scene.frame_start)
    focus = None if job["exports"] else job["object"]
    if focus and find(scene,focus).type!="MESH" and not job["views"]:
        focus = None
    rows,box = geometry(scene,focus)
    meshes = [name for name,rec in rows.items() if rec["type"]=="MESH"]
    d = dict(objects=rows,mesh_names=meshes,actions=[a.name for a in bpy.data.actions],
             animation=any(o.animation_data and o.animation_data.action for o in scene.objects))
    m = dict(objects=len(rows),meshes=len(meshes),dimensions=values(box[1]-box[0]),
             mesh_names=meshes[:8],triangles=sum(rec.get("triangles",0) for rec in rows.values()),
             source_triangles=sum(rec.get("triangles",0) for rec in before.values()),
             interval=[scene.frame_start,scene.frame_end],steps=len(job["steps"]),views=0,
             blender=bpy.app.version_string)
    if job["object"]:
        entry = rows[job["object"]]
        m["focus"] = {k:v[:10] if isinstance(v,list) else v for k,v in entry.items()}
        if "bones" in entry:
            m["focus"]["bone_count"] = len(entry["bones"])
    export(scene,job,out)
    if job["views"]:
        frames = job["frames"] or [scene.frame_start]
        box = bounds_at(scene,frames,job["object"])
        compare = "other" in job
        if compare:
            scene = open_scene(job["other"],fps)
            a,b = bounds_at(scene,frames,job["object"])
            box = np.minimum(box[0],a),np.maximum(box[1],b)
            second = render(scene,job,out,box,frames,"after_")
            scene = open_scene(job["source"],fps)
            files = render(scene,job,out,box,frames,"before_")+second
        else:
            files = render(scene,job,out,box,frames,"")
        m["views"] = len(files)
        d["views"] = [p.name for p in files]
        d["changed_by_view"] = sheet(out,files,job,compare,m)
    m["work_ms"] = round((time.perf_counter()-start)*1000,3)
    return dict(metrics=m,details=d)


if __name__=="__main__":
    for job in json.loads(Path(sys.argv[-1]).read_text(encoding="utf-8"))["jobs"]:
        try:
            data = json.dumps(run(job),allow_nan=False)
        except Exception as exc:
            data = json.dumps({"error":type(exc).__name__+" "+str(exc)[:700]})
        (Path(job["folder"])/"result.json").write_text(data,encoding="utf-8")

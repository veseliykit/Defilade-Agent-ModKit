# Offline ModKit test scene. Executed only by the temporary DefiladeSE mod.
extends Node

var api
var folder: String
var faults: Array = []
var emitted: Dictionary = {}
var objects: Dictionary = {}
var names: Dictionary = {}
var report: Dictionary = {}

func _mod_init(service):
    if not "--modkit-local-review" in OS.get_cmdline_user_args():
        return
    api = service
    folder = str(api.mod_dir).replace("\\","/")
    call_deferred("_start")

func write_json(file_name, value):
    var stream = FileAccess.open(folder.path_join(file_name),FileAccess.WRITE)
    if stream:
        stream.store_string(JSON.stringify(value,"",true,true))
        stream.close()

func problem(code, target, expected, actual, phase = null):
    var key = str([code,target])
    if not emitted.has(key):
        emitted[key] = true
        faults.append({"code":code,"object":target,"expected":expected,"observed":actual,"phase":phase})

func lookup(key):
    var matches = names.get(key,[])
    if matches.size()!=1:
        problem("godot.node",key,1,matches.size())
        return null
    return matches[0]

# Godot names internal helpers with a process-global sequence. Use their
# sibling index so a later copy of the same model yields comparable receipts.
func pose_key(model,node):
    var path = str(model.get_path_to(node))
    if node is PhysicalBoneSimulator3D and str(node.name).begins_with("@PhysicalBoneSimulator3D@"):
        return path.get_base_dir().path_join("@PhysicalBoneSimulator3D@"+str(node.get_index(true)))
    return path

func capture_pose():
    var pose = {}
    for key in objects:
        var n = objects[key]
        if n is Node3D:
            pose[key] = n.global_transform
            if n is Skeleton3D:
                for i in n.get_bone_count():
                    pose[key+":"+str(n.get_bone_name(i))] = n.global_transform * n.get_bone_global_pose(i)
            if n is MeshInstance3D and n.mesh:
                for i in n.get_blend_shape_count():
                    pose[key+"#"+str(i)] = n.get_blend_shape_value(i)
    return pose

func gap(a,b):
    if typeof(a)==TYPE_FLOAT:
        return absf(a-b)
    var d = a.origin.distance_to(b.origin)
    for k in 3:
        d = maxf(d,a.basis[k].distance_to(b.basis[k]))
    return d

func check_mounts(p,phase):
    for m in p.get("mounts",[]):
        var base = lookup(m.base)
        var child = lookup(m.object)
        if not (base is Node3D and child is Node3D):
            problem("godot.mount_type",m.object,"Node3D","invalid base or child")
            continue
        var position = base.to_local(child.global_position)
        var offset = Vector3(m.offset[0],m.offset[1],m.offset[2])
        if position.distance_to(offset)>m.tolerance:
            problem("godot.mount",m.object,m.offset,[position.x,position.y,position.z],phase)

func sample_clip(model,player,clip_name,p,driver=null):
    var a = player.get_animation(clip_name)
    var root = player.get_node_or_null(player.root_node)
    var targets = []
    var broken = []
    for i in a.get_track_count():
        var path = a.track_get_path(i)
        var n = root.get_node_or_null(NodePath(path.get_concatenated_names())) if root else null
        if n==null:
            broken.append(str(path))
            continue
        var dest = str(n.name)
        if n is Skeleton3D and path.get_subname_count()>0 and a.track_get_type(i) in [Animation.TYPE_POSITION_3D,Animation.TYPE_ROTATION_3D,Animation.TYPE_SCALE_3D]:
            var bone = str(path.get_subname(0))
            if n.find_bone(bone)<0:
                broken.append(str(path))
            dest += ":"+bone
        if dest not in targets:
            targets.append(dest)
    if not broken.is_empty():
        problem("godot.tracks",clip_name,0,broken.size())
    if a.length<=0 or a.get_track_count()==0:
        problem("godot.duration",clip_name,"positive interval and tracks",a.length)
    for t in p.get("targets",[]):
        if t not in targets:
            problem("godot.target",t,"direct channel",clip_name)
    if not driver:
        player.play(clip_name)
        player.pause()
    var steps = int(p.get("samples",9))
    var tol = p.get("tolerance",0.0001)
    var initial = {}
    var peak = {}
    var closing = 0.0
    var traces = []
    var seen = 0
    for i in steps:
        var phase = float(i)/(steps-1)
        if driver:
            driver.sample(driver.period*phase,0.0)
        else:
            player.seek(a.length*phase,true)
        var current = capture_pose()
        if i==0:
            initial = current
        var max_step = 0.0
        for key in current:
            var delta = gap(initial[key],current[key])
            if not is_finite(delta):
                problem("godot.nonfinite",key,"finite pose","invalid",phase)
                continue
            peak[key] = maxf(peak.get(key,0.0),delta)
            max_step = maxf(max_step,delta)
        check_mounts(p,phase)
        traces.append([phase,max_step])
        closing = max_step
        seen += 1
    var moved = []
    for key in peak:
        if peak[key]>tol:
            moved.append(key)
    for role in ["fixed","moving"]:
        for name in p.get(role,[]):
            var key = name
            if not peak.has(key):
                var node = lookup(name)
                if not node:
                    continue
                key = pose_key(model,node)
            if not peak.has(key):
                problem("godot.unsampled",name,"3D transform or bone","absent")
            elif role=="fixed" and peak[key]>tol:
                problem("godot.drift",name,tol,peak[key])
            elif role=="moving" and peak[key]<=p.get("min_motion",tol):
                problem("godot.stationary",name,p.get("min_motion",tol),peak[key])
    if p.get("require_motion",true) and moved.is_empty():
        problem("godot.no_motion",clip_name,"observable displacement",0)
    if p.get("loop",false) and closing>tol:
        problem("godot.loop",clip_name,tol,closing)
    var item = {"clip":str(clip_name),"seconds":a.length,"tracks":a.get_track_count(),
        "targets":targets,"unresolved":broken,"samples":seen,"moving":moved,
        "max_delta":peak,"trace":traces,"end_delta":closing,"loop_mode":a.loop_mode}
    if driver:
        var pivot = lookup(p.driver.pivot)
        var test_yaw = 0.35
        var saved = pivot.rotation.y if pivot is Node3D else 0.0
        var yaw_ok = true
        var signed_samples = []
        for factor in [-0.25,0.0,0.25,1.25]:
            var distance = driver.period*factor
            driver.sample(distance,test_yaw)
            var aim = fposmod(factor,1.0)*a.length
            var actual = player.current_animation_position
            signed_samples.append([distance,aim,actual])
            if absf(aim-actual)>maxf(tol,0.0001):
                problem("godot.travel",p.driver.label,aim,actual,factor)
            if not pivot is Node3D or absf(angle_difference(saved+test_yaw,pivot.rotation.y))>maxf(tol,0.0001):
                yaw_ok = false
        if not yaw_ok:
            problem("godot.pivot",p.driver.pivot,"independent rotation","mismatch")
        item["travel"] = signed_samples
        item["yaw_verified"] = yaw_ok
        driver.sample(0.0,0.0)
    else:
        player.seek(0.0,true)
        player.stop()
    report.clips.append(item)

func run_driver(model,players,p):
    var spec = p.driver
    var file = folder.get_base_dir().path_join(spec.script)
    var script = api.load_script(file)
    if not script or players.size()!=1:
        problem("godot.driver",spec.label,"one player and compiled adapter",players.size())
        return
    var driver = script.new()
    if not driver.has_method("bind") or not driver.has_method("sample") or not driver.bind(model,spec.label,{}):
        problem("godot.bind",spec.label,"bound motion driver",false)
        return
    var player = players[0]
    var anim = player.assigned_animation
    if not player.has_animation(anim) or not driver.get("period") or driver.period<=0.0:
        problem("godot.period",spec.label,"positive period and assigned animation",false)
        return
    sample_clip(model,player,anim,p,driver)

func examine(model,p):
    var players = []
    var nodes = [model]
    nodes.append_array(model.find_children("*","",true,false))
    var meshes = 0
    var triangles = 0
    var bones = 0
    var tree = []
    var animation_count = 0
    for n in nodes:
        var key = pose_key(model,n)
        objects[key] = n
        var short_name = str(n.name)
        if not names.has(short_name):
            names[short_name] = []
        names[short_name].append(n)
        var info = {"path":key,"type":n.get_class()}
        if n is Node3D and not n.global_transform.is_finite():
            problem("godot.transform",key,"finite transform","invalid")
        if n is MeshInstance3D and n.mesh:
            meshes += 1
            var count = 0
            var mats = []
            for i in n.mesh.get_surface_count():
                var mat = n.get_active_material(i)
                mats.append(mat.resource_name if mat else "")
                if not mat and p.get("materials",false):
                    problem("godot.material",key,"material on every surface",i)
                if n.mesh is ArrayMesh:
                    var idx = n.mesh.surface_get_array_index_len(i)
                    count += int((idx if idx>0 else n.mesh.surface_get_array_len(i))/3.0)
            triangles += count
            info["triangles"] = count
            info["materials"] = mats
            if n.skin:
                var skeleton = n.get_node_or_null(n.skeleton)
                info["binds"] = n.skin.get_bind_count()
                if not skeleton is Skeleton3D or n.skin.get_bind_count()==0:
                    problem("godot.skin",key,"skeleton and binds",str(n.skeleton))
        if n is Skeleton3D:
            bones += n.get_bone_count()
            info["bones"] = n.get_bone_count()
        if n is AnimationPlayer:
            players.append(n)
            for anim in n.get_animation_list():
                if anim!="RESET":
                    animation_count += 1
        tree.append(info)
    report["tree"] = tree
    report["meshes"] = meshes
    report["triangles"] = triangles
    report["bones"] = bones
    report["animations"] = animation_count
    if meshes==0 or triangles==0:
        problem("godot.geometry",model.name,"triangle meshes",triangles)
    for name in p.get("required",[]):
        lookup(name)
    for name in p.get("parents",{}):
        var n = lookup(name)
        var base = lookup(p.parents[name])
        if n and n.get_parent()!=base:
            problem("godot.parent",name,p.parents[name],str(n.get_parent().name))
    check_mounts(p,0)
    if p.has("clip_count") and p.clip_count!=animation_count:
        problem("godot.clips",model.name,p.clip_count,animation_count)
    if p.has("driver"):
        run_driver(model,players,p)
    else:
        for player in players:
            for anim in player.get_animation_list():
                if anim!="RESET" and (not p.has("clip") or p.clip==anim):
                    sample_clip(model,player,anim,p)
    if p.has("probe"):
        var script = api.load_script("adapter.gd")
        var probe = script.new() if script else null
        if not probe or not probe.has_method("evaluate"):
            problem("godot.adapter",p.probe,"evaluate method","missing")
        else:
            var answer = probe.evaluate(model,api,p.probe)
            if not answer is Dictionary or not answer.get("checks") is Dictionary or answer.checks.is_empty():
                problem("godot.adapter",p.probe,"checks dictionary","missing")
            else:
                report["adapter"] = answer
                for label in answer.checks:
                    if not is_same(answer.checks[label],true):
                        problem("godot.check",label,true,answer.checks[label])
    if report.clips.is_empty() and (p.has("clip") or p.get("require_motion",false) or p.get("loop",false) or p.has("moving") or p.has("fixed") or p.has("targets")):
        problem("godot.animation",model.name,"matching clip","missing")

func review_image(model,viewport,job):
    var settings = job.preview
    var bounds = AABB()
    var first = true
    var player = null
    for node in objects.values():
        if node is AnimationPlayer and not player and not report.clips.is_empty():
            if node.has_animation(report.clips[0].clip):
                player = node
        if node is MeshInstance3D and node.mesh:
            var bb = node.global_transform * node.get_aabb()
            bounds = bb if first else bounds.merge(bb)
            first = false
    if first:
        problem("godot.camera","model","framed bounds","empty")
        return
    var view = {"hero":Vector3(1,0.78,1.35),"front":Vector3(0,0,1),
        "back":Vector3(0,0,-1),"side":Vector3(1,0,0),"top":Vector3(0,1,0.0001)}
    var direction = view[settings.view].normalized()
    var extent = maxf(0.1,bounds.size.length())
    var center = bounds.get_center()
    var camera = Camera3D.new()
    viewport.add_child(camera)
    camera.position = center+direction*extent*2.0
    camera.look_at(center)
    camera.projection = Camera3D.PROJECTION_ORTHOGONAL
    camera.size = extent*1.07
    camera.keep_aspect = Camera3D.KEEP_HEIGHT
    camera.far = extent*6
    camera.current = true
    var world_env = Environment.new()
    world_env.background_mode = Environment.BG_COLOR
    world_env.background_color = Color(0.13,0.16,0.21)
    world_env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
    world_env.ambient_light_color = Color(0.84,0.9,1.0)
    world_env.ambient_light_energy = 0.6
    camera.environment = world_env
    for i in 2:
        var light = DirectionalLight3D.new()
        viewport.add_child(light)
        light.rotation_degrees = Vector3(-46,-32,0) if i==0 else Vector3(-25,132,0)
        light.light_energy = 2.2 if i==0 else 1.0
        light.light_color = Color(1.0,0.94,0.82) if i==0 else Color(0.75,0.86,1)
    if player and not report.clips.is_empty():
        var clip = report.clips[0]
        player.play(clip.clip)
        player.pause()
        player.seek(clip.seconds*settings.phase,true)
    viewport.msaa_3d = Viewport.MSAA_4X
    viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
    for frame in 3:
        await get_tree().process_frame
        RenderingServer.force_draw(false)
    var image = viewport.get_texture().get_image()
    if not image or image.is_empty() or image.save_png(folder.path_join("preview.png"))!=OK:
        problem("godot.preview",model.name,"PNG from game viewport","capture failed")
        return
    var pixels = {}
    for x in range(0,image.get_width(),8):
        for y in range(0,image.get_height(),8):
            pixels[image.get_pixel(x,y).to_rgba32()] = true
    if pixels.size()<3:
        problem("godot.blank",model.name,"nonblank render",pixels.size())
    report["image"] = [image.get_width(),image.get_height(),pixels.size()]
    if settings.seconds>0:
        await review_playback(camera,center,player,settings)

func review_playback(camera,center,player,settings):
    # Drive a private animation by normalized phase. Leave the imported loop mode intact.
    var start = Time.get_ticks_msec()
    var last = start
    var phase = float(settings.phase)
    var paused = false
    var held = false
    var frames = 0
    var duration = 0.0
    if player and not report.clips.is_empty():
        duration = float(report.clips[0].seconds)
    while Time.get_ticks_msec()-start < settings.seconds*1000.0:
        await get_tree().process_frame
        var now = Time.get_ticks_msec()
        var dt = (now-last)/1000.0
        last = now
        if Input.is_key_pressed(KEY_ESCAPE):
            break
        var orbit = int(Input.is_key_pressed(KEY_D))-int(Input.is_key_pressed(KEY_A))
        if orbit!=0:
            camera.position = center+(camera.position-center).rotated(Vector3.UP,orbit*dt)
            camera.look_at(center)
        if duration>0.0:
            var space = Input.is_key_pressed(KEY_SPACE)
            if space and not held:
                paused = not paused
            held = space
            var scrub = int(Input.is_key_pressed(KEY_RIGHT))-int(Input.is_key_pressed(KEY_LEFT))
            if scrub!=0:
                paused = true
                phase = fposmod(phase+scrub*dt*0.25,1.0)
            elif not paused:
                phase = fposmod(phase+dt/duration,1.0)
            player.seek(duration*phase,true)
        frames += 1
    report["playback_frames"] = frames

func run_job(job):
    var began = Time.get_ticks_msec()
    faults = []
    emitted = {}
    objects = {}
    names = {}
    report = {"clips":[],"faults":faults,"name":job.source.get_file(),"index":job.index}
    var container = SubViewportContainer.new()
    var layer = CanvasLayer.new()
    layer.layer = 120
    add_child(layer)
    layer.add_child(container)
    container.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    var viewport = SubViewport.new()
    viewport.own_world_3d = true
    viewport.size = Vector2i(768,768)
    viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
    container.add_child(viewport)
    if job.has("preview"):
        var outer = get_viewport().get_visible_rect().size
        var span = minf(outer.x,outer.y)
        container.set_anchors_and_offsets_preset(Control.PRESET_TOP_LEFT)
        container.size = Vector2(768,768)
        container.scale = Vector2.ONE*(span/768.0)
        container.position = (outer-Vector2.ONE*span)*0.5
    else:
        layer.visible = false
    var model = api.load_gltf(job.source)
    if model:
        viewport.add_child(model)
        examine(model,job.profile)
        if job.has("preview"):
            await review_image(model,viewport,job)
    else:
        problem("godot.import",report.name,"importable GLB","null")
    layer.free()
    names.clear()
    objects.clear()
    report["ms"] = Time.get_ticks_msec()-began
    return report

# Record declarations only. Never read instance values or serialize callbacks.
func type_label(item):
    var named = str(item.get("class_name",""))
    if not named.is_empty():
        return named
    var tag = int(item.get("type",0))
    if tag==TYPE_NIL:
        return "Variant" if int(item.get("usage",0)) & PROPERTY_USAGE_NIL_IS_VARIANT else "void"
    return type_string(tag)

func declarations(methods,properties,signals):
    var entries = []
    for group in [["method",methods],["signal",signals],["property",properties]]:
        for item in group[1]:
            var label = str(item.name)
            if not label.is_valid_identifier() or label.begins_with("@"):
                continue
            if group[0]=="property" and int(item.get("usage",0)) & (PROPERTY_USAGE_GROUP | PROPERTY_USAGE_CATEGORY | PROPERTY_USAGE_SUBGROUP):
                continue
            var params = []
            for arg in item.get("args",[]):
                params.append(str(arg.name)+":"+type_label(arg))
            var value = type_label(item) if group[0]=="property" else type_label(item.get("return",{}))
            entries.append([group[0],label,params,value,item.get("default_args",[]).size(),bool(int(item.get("flags",0)) & METHOD_FLAG_VARARG)])
    return entries

func script_entries(scr):
    return declarations(scr.get_script_method_list(),scr.get_script_property_list(),scr.get_script_signal_list())

func enum_entries(scr):
    var enums={}
    var constants=scr.get_script_constant_map()
    for label in constants:
        var values=constants[label]
        if not values is Dictionary or values.is_empty() or values.size()>512:continue
        var valid=true
        for key in values:
            if typeof(key) not in [TYPE_STRING,TYPE_STRING_NAME] or not str(key).is_valid_identifier() or typeof(values[key])!=TYPE_INT:
                valid=false
                break
        if valid:enums[str(label)]=values
    return enums

func engine_inventory(resources):
    var enums={"sdk":enum_entries(api.get_script())}
    var missing=[]
    var sections = {"sdk":script_entries(api.get_script())}
    var bases = {}
    var game = api.get_game()
    var nodes = [game]
    nodes.append_array(game.find_children("*","",true,false))
    for node in nodes:
        var scr = node.get_script()
        if not scr is Script:
            continue
        var path = str(scr.resource_path)
        if not path.begins_with("res://") or path.contains("::"):
            continue
        var key = "game/"+path.trim_prefix("res://")
        if not sections.has(key):
            sections[key] = script_entries(scr)
            bases[key] = str(node.get_class())
            enums[key]=enum_entries(scr)
    # Inspect class resources without instantiating or entering a match.
    for path in resources:
        var key="game/"+path
        if sections.has(key):continue
        var uri="res://"+path
        if not ResourceLoader.exists(uri):
            missing.append(path)
            continue
        var scr=load(uri)
        if not scr is Script:
            missing.append(path)
            continue
        sections[key]=script_entries(scr)
        bases[key]=str(scr.get_instance_base_type())
        enums[key]=enum_entries(scr)
    for cls in ["Camera3D","Node3D","Viewport","Input","InputEvent","InputEventMouseMotion","InputEventKey","Node"]:
        if ClassDB.class_exists(cls):
            var key = "godot/"+cls
            sections[key] = declarations(ClassDB.class_get_method_list(cls,true),ClassDB.class_get_property_list(cls,true),ClassDB.class_get_signal_list(cls,true))
            bases[key] = str(ClassDB.get_parent_class(cls))
    var sdk = api.get_se().get_script().get_script_constant_map()
    return {"sections":sections,"bases":bases,"enums":enums,"missing":missing,"sdk":str(sdk.get("SE_VERSION","unknown")),
        "api_version":str(api.get_script().get_script_constant_map().get("API_VERSION","unknown")),
        "in_match":api.is_in_match()}

func _start():
    var config = api.load_json("request.json",{})
    if not config.has("nonce"):
        return
    for i in 6:
        await get_tree().process_frame
    var userdir = OS.get_user_data_dir().replace("\\","/").simplify_path().to_lower()
    var expected = OS.get_environment("APPDATA").replace("\\","/").simplify_path().to_lower()+"/"
    var status = {"nonce":config.nonce,"engine":Engine.get_version_info().string,
        "display":DisplayServer.get_name(),"game":api.get_game()!=null,
        "isolated":userdir.begins_with(expected),"online":api.is_online_mp(),"jobs":[]}
    if status.game and status.isolated and not status.online:
        if config.get("session",false):
            var link=api.load_script("live.gd")
            if link:
                var service=link.new()
                await service.serve(self,config,status)
            get_tree().quit(0)
            return
        if config.get("inventory",false):
            status["inventory"] = engine_inventory(config.get("resources",[]))
        for job in config.jobs:
            if api.is_online_mp():
                status.online = true
                break
            var res = await run_job(job)
            status.jobs.append(res)
    write_json("response.json",status)
    if status.display!="headless":
        for frame in 3:
            await get_tree().process_frame
    get_tree().quit(0)

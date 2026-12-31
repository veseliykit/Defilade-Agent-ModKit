# Isolated cooperative command loop. No console, arbitrary property access or network listener.
extends RefCounted

var host
var api
var folder
var fixture
var key
var view
var model
var tracing=false
var records=[]
var dropped=0
var trace_begin=0
var limit=4096
var events=["tick","vehicle_spawned","squad_spawned","soldier_spawned","match_started","match_ended","node_added","node_removed","setting_changed"]

func publish(file,data):
    host.write_json(file+".tmp",data)
    DirAccess.rename_absolute(folder.path_join(file+".tmp"),folder.path_join(file))

func event(a=null,b=null,_c=null,d=null):
    if not tracing: return
    var which=d if d!=null else b
    if records.size()>=limit:
        dropped+=1
        return
    records.append([Time.get_ticks_usec()-trace_begin,which,a.get_class() if is_instance_valid_object(a) else ""])

func is_instance_valid_object(x):
    return typeof(x)==TYPE_OBJECT and is_instance_valid(x)

func trace_data():
    return {"events":records,"dropped":dropped,"active":tracing,"elapsed_us":Time.get_ticks_usec()-trace_begin}

func clear():
    if is_instance_valid(view): view.free()
    model=null
    view=null
    host.names.clear()
    host.objects.clear()

func vec(x):
    return [x.x,x.y,x.z]

func camera_info(cam):
    if not cam: return {}
    return {"position":vec(cam.global_position),"rotation":vec(cam.global_rotation),"size":cam.size,
          "projection":cam.projection,"fov":cam.fov,"near":cam.near,"far":cam.far,"current":cam.current}

func info(n,path):
    var row={"path":path,"type":n.get_class(),"children":n.get_child_count()}
    if n is Node3D:
        row.merge({"visible":n.is_visible_in_tree(),"position":vec(n.position),"rotation":vec(n.rotation),"scale":vec(n.scale)})
    if n is MeshInstance3D and n.mesh:
        row["surfaces"]=n.mesh.get_surface_count()
        row["layers"]=n.layers
    if n is Skeleton3D: row["bones"]=n.get_bone_count()
    if n is Camera3D: row["camera"]=camera_info(n)
    if n is AnimationPlayer: row["playing"]=n.is_playing()
    if model and (model==n or model.is_ancestor_of(n)): row["name"]=str(n.name).left(96)
    return row

func tree(p):
    var base=model if p.scope=="model" else api.get_game()
    if not base: return {"error":"scope not loaded"}
    if p.has("node"):
        var n=base
        for part in p.node.trim_prefix("0").split("/",false):
            if int(part)>=n.get_child_count():return {"error":"unknown path"}
            n=n.get_child(int(part))
        return info(n,p.node)
    var pending=[[base,"0"]]
    var rows=[]
    while not pending.is_empty() and rows.size()<int(p.limit):
        var pair=pending.pop_back()
        var child=pair[0]
        rows.append(info(child,pair[1]))
        for i in range(child.get_child_count()-1,-1,-1):
            pending.append([child.get_child(i),pair[1]+"/"+str(i)])
    return {"scope":p.scope,"tree":rows,"truncated":not pending.is_empty()}

func evidence(scope):
    var vp=view if scope=="model" else api.get_game().get_viewport()
    var cam=vp.get_camera_3d() if scope=="model" else api.get_camera()
    var env={"scope":scope,"match":api.is_in_match(),"size":[vp.size.x,vp.size.y],
        "scale":vp.scaling_3d_scale,"msaa":vp.msaa_3d,"camera":camera_info(cam),
        "hz":Engine.physics_ticks_per_second,"cap":Engine.max_fps,"vsync":DisplayServer.window_get_vsync_mode(),
        "soldiers":api.get_soldiers().size(),"vehicles":api.get_vehicles().size()}
    var proof={}
    if fixture and scope=="game":
        proof=fixture.evidence(api)
        env["fixture"]=proof.get("conditions",{})
    return {"conditions":env,"proof":proof}

func stats(vp):
    var gpu=0.0
    var cpu=0.0
    if RenderingServer.has_method("viewport_get_measured_render_time_gpu"):
        gpu=RenderingServer.call("viewport_get_measured_render_time_gpu",vp.get_viewport_rid())
        cpu=RenderingServer.call("viewport_get_measured_render_time_cpu",vp.get_viewport_rid())
    return {"viewport_gpu_ms":maxf(gpu,0.0),"viewport_cpu_ms":maxf(cpu,0.0),"draw_calls":vp.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE,Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME),
        "primitives":vp.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE,Viewport.RENDER_INFO_PRIMITIVES_IN_FRAME),
        "rendered":vp.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE,Viewport.RENDER_INFO_OBJECTS_IN_FRAME),
        "all_draw_calls":Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
        "nodes":Performance.get_monitor(Performance.OBJECT_NODE_COUNT),"objects":Performance.get_monitor(Performance.OBJECT_COUNT),
        "orphans":Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT),
        "texture_bytes":Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED),"video_bytes":Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED),
        "process_ms":Performance.get_monitor(Performance.TIME_PROCESS)*1000.0,"physics_ms":Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS)*1000.0,
        "bodies":Performance.get_monitor(Performance.PHYSICS_3D_ACTIVE_OBJECTS)}

func sample(p):
    var vp=view if p.scope=="model" else api.get_game().get_viewport()
    if not vp or tracing: return {"error":"load the scope and stop tracing first"}
    if RenderingServer.has_method("viewport_set_measure_render_time"):
        RenderingServer.call("viewport_set_measure_render_time",vp.get_viewport_rid(),true)
    var old=RenderingServer.render_loop_enabled
    var cap=Engine.max_fps
    RenderingServer.render_loop_enabled=false
    Engine.max_fps=0
    var batches=[]
    var error=""
    for j in int(p.rounds):
        var series=[]
        var counters=[]
        var t=0
        var before={}
        for i in range(-int(p.warmup),int(p.frames)):
            await host.get_tree().process_frame
            if api.is_online_mp():
                error="online"
                break
            RenderingServer.force_draw(false)
            if RenderingServer.has_method("force_sync"):RenderingServer.call("force_sync")
            var now=Time.get_ticks_usec()
            if i==-1:
                before=evidence(p.scope)
                now=Time.get_ticks_usec()
            if i>=0:
                series.append(now-t)
                if i%10==0 or i==int(p.frames)-1:
                    counters.append(stats(vp))
            t=now
        if error:break
        batches.append({"us":series,"counters":counters,"start":before,"end":evidence(p.scope)})
    if RenderingServer.has_method("viewport_set_measure_render_time"):
        RenderingServer.call("viewport_set_measure_render_time",vp.get_viewport_rid(),false)
    Engine.max_fps=cap
    RenderingServer.render_loop_enabled=old
    if error:return {"error":error}
    return {"batches":batches,"method":"forced-draw-v1","sync":RenderingServer.has_method("force_sync")}

func handle(op,p):
    match op:
        "scenario_step":
            if not fixture or not api.is_in_match() or api.is_online_mp():return {"error":"offline match required"}
            if p.has("action"):
                if not fixture.has_method("step"):return {"error":"adapter has no step method"}
                var accepted=await fixture.step(api,p.action,p.get("params",{}))
                if not is_same(accepted,true):
                    var why=str(fixture.failure()).left(96) if fixture.has_method("failure") else ""
                    return {"error":("adapter rejected "+str(p.action)+" "+why).strip_edges()}
            for i in int(p.get("frames",0)):
                await host.get_tree().physics_frame
                if api.is_online_mp() or not api.is_in_match():return {"error":"match ended"}
            var sample=fixture.evidence(api)
            if not sample is Dictionary or JSON.stringify(sample).length()>16384:return {"error":"invalid evidence"}
            return {"match":api.is_in_match(),"ok":is_same(sample.get("ok"),true),
                "soldiers":api.get_soldiers().size(),"vehicles":api.get_vehicles().size(),"proof":sample}
        "status":return {"match":api.is_in_match(),"loaded":model!=null,"tracing":tracing,"soldiers":api.get_soldiers().size(),"vehicles":api.get_vehicles().size()}
        "unload","reset","stop":
            clear()
            if op!="unload":
                tracing=false
                records=[]
                dropped=0
            return {"loaded":false}
        "trace_start":
            trace_begin=Time.get_ticks_usec()
            records=[]
            dropped=0
            tracing=true
            return {"active":true}
        "trace_events","trace_stop":
            if op=="trace_stop":tracing=false
            return trace_data()
        "camera":return camera_info(api.get_camera())
        "selected":
            var out={}
            var targets=[api.get_game()]
            for prop in ["command","rts_commander"]:
                var target=api.get_game_prop(prop,null)
                if is_instance_valid_object(target):targets.append(target)
            for k in ["picked","selection_squads","chosen","sel","selected","selected_squad","selected_vehicle","selected_soldier","selection","selected_squads","selected_vehicles"]:
                for j in targets.size():
                    if api.has_prop(targets[j],k):
                        var obj=targets[j].get(k)
                        out[str(j)+"/"+k]=obj.size() if obj is Array or obj is Dictionary else (obj.get_class() if is_instance_valid_object(obj) else null)
            for j in targets.size():
                var n=targets[j]
                if not n.get_script():continue
                for field in n.get_script().get_script_property_list():
                    var k=str(field.name)
                    if "select" in k or "picked" in k or k.begins_with("sel_") or k=="_sel":
                        var v=n.get(k)
                        out[str(j)+"/"+k]=v.size() if v is Array or v is Dictionary else (v.get_class() if is_instance_valid_object(v) else null)
            return {"fields":out}
        "tree","properties","snapshot":return tree(p)
        "sample":return await sample(p)
        "trial":
            if model or tracing:return {"error":"trial requires an empty preview and no trace"}
            var runner=api.load_script("optimize.gd").new()
            return await runner.trial(self,p)
        "load":
            if not str(p.sha).is_valid_hex_number(false) or str(p.sha).length()!=64:return {"error":"invalid file identity"}
            var src=folder.path_join(p.sha+".glb")
            if FileAccess.get_sha256(src)!=p.sha:return {"error":"bad digest"}
            var next=api.load_gltf(src)
            if not next:return {"error":"model did not load"}
            clear()
            view=SubViewport.new()
            view.own_world_3d=true
            view.size=Vector2i(768,768)
            view.render_target_update_mode=SubViewport.UPDATE_ALWAYS
            host.add_child(view)
            model=next
            view.add_child(model)
            host.objects={}
            host.names={}
            host.faults=[]
            host.emitted={}
            host.report={"clips":[],"faults":host.faults}
            host.examine(model,{})
            await host.review_image(model,view,{"preview":{"view":"hero","phase":0.0,"seconds":0}})
            return host.report
        "validate":
            if not model:return {"error":"no model"}
            host.objects={}
            host.names={}
            host.faults=[]
            host.emitted={}
            host.report={"clips":[],"faults":host.faults}
            host.examine(model,p.profile)
            return host.report
        "capture":
            var target=view if model else api.get_game().get_viewport()
            RenderingServer.force_draw(false)
            var img=target.get_texture().get_image()
            if not img or img.is_empty() or img.save_png(folder.path_join("shot.png"))!=OK:return {"error":"capture unavailable"}
            return {"width":img.get_width(),"height":img.get_height(),"model":model!=null}
    return {"error":"unknown operation"}

func serve(parent,config,status):
    host=parent
    api=parent.api
    folder=parent.folder
    key=config.nonce
    if config.fixture:
        fixture=api.load_script("adapter.gd").new()
        if not fixture or not fixture.has_method("prepare") or not fixture.has_method("evidence"):return
        var ok=await fixture.prepare(api)
        if not is_same(ok,true) or api.is_online_mp():return
    for name in events:api.on(name,event.bind(name))
    status.merge({"match":api.is_in_match(),"ready":true,"sdk":str(api.get_se().get_script().get_script_constant_map().get("SE_VERSION","unknown")),
        "hardware":[RenderingServer.get_video_adapter_name(),RenderingServer.get_current_rendering_method(),OS.get_processor_name()]})
    publish("ready.json",status)
    var seq=1
    var last=Time.get_ticks_msec()
    while Time.get_ticks_msec()-last<config.idle*1000 and not api.is_online_mp():
        await host.get_tree().process_frame
        var file="call-%d.json"%seq
        if not FileAccess.file_exists(folder.path_join(file)):continue
        # A visible file can still fail to open briefly on Windows.
        # Retry just the read. Never execute a request twice.
        var req=null
        for attempt in 4:
            if attempt:await host.get_tree().process_frame
            if api.is_online_mp():break
            var handle=FileAccess.open(folder.path_join(file),FileAccess.READ)
            if not handle:continue
            var data=handle.get_as_text()
            handle.close()
            var parser=JSON.new()
            if parser.parse(data)==OK and parser.data is Dictionary:
                req=parser.data
                break
        if req==null:break
        if req.get("nonce")!=key or req.get("seq")!=seq or api.is_online_mp():break
        var answer=await handle(req.op,req.params)
        var r={"nonce":key,"seq":seq,"op":req.op,"online":api.is_online_mp(),"isolated":status.isolated,"data":answer}
        if answer.has("error"):r["error"]=answer.error
        publish("reply-%d.json"%seq,r)
        if req.op=="stop":break
        seq+=1
        last=Time.get_ticks_msec()
    clear()
    publish("ended.json",{"closed":true})

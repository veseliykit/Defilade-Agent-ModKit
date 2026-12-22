extends RefCounted

var assigned=[]
var targets=[]
func place():
    for i in assigned.size():
        var u=assigned[i]
        u.position=targets[i]
        if u is Node3D:
            u.rotation.y=0.0
            u.reset_physics_interpolation()

func prepare(api):
    var g=api.get_game()
    var c=load("res://scripts/core/match_config.gd").new()
    c.mode=c.Mode.SANDBOX
    c.style=c.Style.DESERT
    c.layout=c.Layout.COUNTRY
    c.map_seed=451206
    c.fps_cap=0
    c.vsync=false
    c.own_frame_rate=false
    c.auto_battle=false
    c.versus=false
    c.backdrop=false
    c.spectator=false
    c.set_factions([0,1])
    seed(451206)
    c.flag_deal=1449
    c.fx_deal=4782
    g._on_start_requested(c)
    for j in 35: await g.get_tree().process_frame
    var types=load("res://scripts/vehicles/vehicle.gd").get_script_constant_map().Kind
    var units=[]
    var anchors=[]
    var point=Vector3(0,0,0)
    for i in 32:
        var s=g.spawn_rts_infantry(0,point+Vector3((i%8-3.5)*1.6,0,7+2*floori(i/8.0)),0)
        if s: units.append(s)
        anchors.append(point+Vector3((i%8-3.5)*1.6,0,7+2*floori(i/8.0)))
    for i in 8:
        var k=["LEOPARD","BRADLEY","STRYKER","SAM","APC","EXCAVATOR","LEOPARD","STRYKER"][i]
        var v=g.spawn_rts_vehicle(0,point+Vector3((i%4-1.5)*8,0,-12+10*floori(i/4.0)),types[k],null)
        if v: units.append(v)
        anchors.append(point+Vector3((i%4-1.5)*8,0,-12+10*floori(i/4.0)))
    g._cam_zoom=48.0
    g._zoom_to=48.0
    g._cam_pivot.position=point
    g._apply_camera()
    for i in 180:
        await g.get_tree().process_frame
        if api.is_online_mp(): return false
    if not api.is_in_match() or units.size()!=40:return false
    assigned.append_array(api.get_soldiers())
    assigned.append_array(api.get_vehicles())
    if assigned.size()!=anchors.size():return false
    targets=anchors
    g._noinput=true
    g.get_tree().paused=false
    for layer in g.get_tree().root.find_children("*","CanvasLayer",true,false):
        if not layer.find_child("*Viewport*",true,false):
            layer.visible=false
    if g.tester_menu and g.tester_menu.has_method("hide"):g.tester_menu.hide()
    g.get_tree().process_frame.connect(place)
    for i in 8:
        place()
        await g.get_tree().process_frame
    return true

func evidence(api):
    var g=api.get_game()
    var positions=[]
    var il_men=0
    var il_veh=[]
    for u in api.get_soldiers():
        positions.append([u.team,str(u.global_position)])
        if u.find_child("IL_Infantry",true,false):il_men+=1
    for v in api.get_vehicles():
        positions.append([v.team,v.kind,str(v.global_position)])
        var marker=v.find_child("Israel_*",true,false)
        if marker:il_veh.append(str(marker.name))
    var c=g.cfg
    var setup={"map":c.map_seed,"layout":c.layout,"mode":c.mode,"style":c.style,"graphics":c.graphics,
        "flag":c.flag_deal,"fx":c.fx_deal,"team":g.player_team,"west":g.faction_of(0)==0,
        "paused":g.get_tree().paused,"positions":positions}
    return {"conditions":setup,"ok":positions.size()==40 and setup.west and not setup.paused,
        "time":g.sim_time,"israel_infantry":il_men,"israel_vehicles":il_veh}

extends RefCounted

func trial(service,p):
    var cache=service.api.load_script("static_cells.gd").new()
    var templates=[]
    for sha in p.hashes:
        if not sha.is_valid_hex_number(false) or sha.length()!=64:
            cache.release()
            return {"error":"bad asset key"}
        var obj=cache.cached(service.api,service.folder.path_join(sha+".glb"),sha)
        if not obj:
            cache.release()
            return {"error":"failed to import prototype"}
        templates.append(obj)
    var result=await render(service,p,templates,cache)
    cache.clear()
    cache.release()
    service.clear()
    return result

func render(service,p,templates,cache):
    var owner_node=service.host
    var viewport=SubViewport.new()
    viewport.size=Vector2i(768,768)
    viewport.own_world_3d=true
    owner_node.add_child(viewport)
    service.view=viewport
    var base=Node3D.new()
    service.model=base
    viewport.add_child(base)
    var width=ceili(sqrt(p.copies))
    var radius=0.0
    var parts=cache.parts(templates[0])
    if parts.is_empty():return {"error":"incompatible rigid asset"}
    for part in parts:
        var box=part[1]*part[0].get_aabb()
        radius=maxf(maxf(radius,box.size.length()),maxf(box.end.length(),box.position.length()))
    var places=[]
    for j in int(p.copies):
        var pos=Vector3(j%width,0,floori(j/float(width)))-Vector3(width-1,0,width-1)*0.5
        var xf=Transform3D(Basis.IDENTITY,pos*maxf(radius*1.1,0.25))
        places.append({"layer":"yard","transform":xf})
        var obj=cache.cached(service.api,"",p.hashes[0]).duplicate(0)
        obj.transform=xf*obj.transform
        base.add_child(obj)
    owner_node.objects={}
    owner_node.faults=[]
    owner_node.emitted={}
    owner_node.report={"clips":[]}
    for node in base.find_children("*","MeshInstance3D",true,false):
        owner_node.objects[node.get_instance_id()]=node
    await owner_node.review_image(base,viewport,{"preview":{"view":"hero","phase":0,"seconds":0}})
    if owner_node.faults.size():return {"error":"camera setup failed"}
    var answer={"cache_hits":cache.hits,"plain_stats":{"instances":base.get_child_count()}}
    answer.plain=await service.sample(p.sample)
    if answer.plain.has("error"):return answer.plain
    var a=viewport.get_texture().get_image()
    if not a or a.save_png(service.folder.path_join("plain.png"))!=OK:return {"error":"first capture failed"}
    owner_node.objects.clear()
    for child in base.get_children():child.free()
    if not cache.build(base,templates,p.distances,places,p.cell,p.get("centered",false)):return {"error":"unsupported rigid scene"}
    var eye=Vector3(0,0,radius*width*0.8)
    var off=cache.update(eye,[])
    if off.groups!=0:return {"error":"layer mask failed"}
    answer.optimized_stats=cache.update(eye,["yard"])
    answer.optimized_stats["observer_z"]=eye.z
    answer.optimized_stats["instances"]=0
    for n in answer.optimized_stats.levels:answer.optimized_stats.instances+=n
    answer.optimized=await service.sample(p.sample)
    if answer.optimized.has("error"):return answer.optimized
    var b=viewport.get_texture().get_image()
    if not b or b.save_png(service.folder.path_join("optimized.png"))!=OK:return {"error":"second capture failed"}
    var changed=0
    for x in range(0,a.get_width(),2):
        for y in range(0,a.get_height(),2):
            var c=a.get_pixel(x,y)
            var d=b.get_pixel(x,y)
            if maxf(absf(c.r-d.r),maxf(absf(c.g-d.g),absf(c.b-d.b)))>0.04:changed+=1
    answer.changed=float(changed)*4.0/(a.get_width()*a.get_height())
    return answer

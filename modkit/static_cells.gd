# Static, rigid decoration only. Local placement transforms are relative to parent.
# Keep the cache alive while building. Call release() to free detached prototypes.
extends RefCounted

var prototypes={}
var hits=0
var cells=[]
var ranges=[]
var batch_count=0

func cached(api,path,sha):
    if prototypes.has(sha):
        hits+=1
        return prototypes[sha]
    if FileAccess.get_sha256(path)!=sha:return null
    var obj=api.load_gltf(path)
    if not obj:return null
    prototypes[sha]=obj
    return obj

func release():
    for obj in prototypes.values():
        if is_instance_valid(obj):obj.free()
    prototypes.clear()
    hits=0

func parts(model):
    var output=[]
    var stack=[[model,Transform3D.IDENTITY]]
    while not stack.is_empty():
        var item=stack.pop_back()
        var node=item[0]
        if not node is Node3D or node.get_script():return []
        if not node.visible:continue
        var transform=item[1]*node.transform
        if node is MeshInstance3D:
            if not node.mesh or node.skin or node.get_blend_shape_count()>0:return []
            for slot in node.mesh.get_surface_count():
                if node.get_surface_override_material(slot):return []
            output.append([node,transform])
        elif node.get_class()!="Node3D":return []
        for child in node.get_children():stack.append([child,transform])
    return output

func build(parent,templates,distances,places,tile_size,centered=false):
    if templates.size()!=distances.size()+1 or tile_size<=0 or places.is_empty():return false
    var variants=[]
    var previous=0
    for d in distances:
        if d<=previous:return false
        previous=d
    for proto in templates:
        var variant=parts(proto)
        if variant.is_empty():return false
        variants.append(variant)
    var groups={}
    for place in places:
        var xf=place.transform
        var shift=0.5 if centered else 0.0
        var k=[place.layer,floori(xf.origin.x/tile_size+shift),floori(xf.origin.z/tile_size+shift)]
        if not groups.has(k):groups[k]=[]
        groups[k].append(xf)
    clear()
    ranges=distances.duplicate()
    for k in groups:
        var poses=groups[k]
        var anchor=Node3D.new()
        parent.add_child(anchor)
        var center=Vector3.ZERO
        for xf in poses:center+=xf.origin
        anchor.position=center/float(poses.size())
        var inverse=anchor.transform.affine_inverse()
        for nodes in variants:
            var tier=Node3D.new()
            anchor.add_child(tier)
            tier.visible=anchor.get_child_count()==1
            for part in nodes:
                var source=part[0]
                var multi=MultiMesh.new()
                multi.transform_format=MultiMesh.TRANSFORM_3D
                multi.mesh=source.mesh
                multi.instance_count=poses.size()
                for i in poses.size():
                    multi.set_instance_transform(i,inverse*poses[i]*part[1])
                var batch=MultiMeshInstance3D.new()
                batch.multimesh=multi
                batch.material_override=source.material_override
                batch.cast_shadow=source.cast_shadow
                batch.layers=source.layers
                tier.add_child(batch)
                batch_count+=1
        cells.append({"layer":k[0],"anchor":anchor,"copies":poses.size(),"tier":0})
    return true

# World-space observer. An empty layer allowlist hides every layer.
func update(observer,active_layers):
    var counts=[]
    counts.resize(ranges.size()+1)
    counts.fill(0)
    var visible_groups=0
    for cell in cells:
        var anchor=cell.anchor
        anchor.visible=cell.layer in active_layers
        if not anchor.visible:continue
        var distance=observer.distance_to(anchor.global_position)
        var tier=0
        while tier<ranges.size() and distance>=ranges[tier]:tier+=1
        if tier!=cell.tier:
            anchor.get_child(cell.tier).visible=false
            anchor.get_child(tier).visible=true
            cell.tier=tier
        counts[tier]+=cell.copies
        visible_groups+=anchor.get_child(tier).get_child_count()
    return {"levels":counts,"groups":visible_groups,"cells":cells.size(),"allocated":batch_count}

func clear():
    for cell in cells:
        if is_instance_valid(cell.anchor):cell.anchor.free()
    cells.clear()
    batch_count=0

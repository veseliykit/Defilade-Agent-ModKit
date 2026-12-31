"""One-pass authoring helper. Run inside Blender with a neutral rig and final geometry."""
import numpy as np

def measure_variants(rig, selections, *, height=(1.79,1.90), span=(1.76,1.86),
                     budget=38000, joints=22, shoulder=(1.43,1.46)):
    """selections maps export names to mesh objects. Reuse shared instances within this call."""
    cache, result = {}, {}
    if len(rig.data.bones) != joints:
        raise ValueError(f'Expected {joints} bones')
    for key, selection in selections.items():
        subset=list(selection)
        if not subset or len(set(subset)) != len(subset):
            raise ValueError(f'{key}: empty or repeated selection')
        for obj in subset:
            if obj in cache:
                continue
            mesh=obj.data
            if obj.type!='MESH' or not mesh.vertices or not mesh.uv_layers:
                raise ValueError(f'{obj.name}: mesh / UV')
            if not any(m.type=='ARMATURE' and m.object==rig for m in obj.modifiers):
                raise ValueError(f'{obj.name}: missing rig')
            if any(not v.groups or abs(sum(g.weight for g in v.groups)-1)>.001 for v in mesh.vertices):
                raise ValueError(f'{obj.name}: skin weights')
            p=np.empty(len(mesh.vertices)*3,np.float32)
            mesh.vertices.foreach_get("co",p)
            m=np.asarray(obj.matrix_world)
            p=p.reshape(-1,3)@m[:3,:3].T+m[:3,3]
            cache[obj]=(p.min(0),p.max(0),sum(len(f.vertices)-2 for f in mesh.polygons))
        parts=[cache[obj] for obj in subset]
        low=np.min([t[0] for t in parts],0)
        dims=np.max([t[1] for t in parts],0)-low
        count=sum(t[2] for t in parts)
        if count>budget or not (height[0]<=dims[2]<=height[1] and span[0]<=dims[0]<=span[1]):
            raise ValueError(f'{key}: {count} triangles, XYZ {dims} m')
        if shoulder:
            for side in ('Left','Right'):
                z=(rig.matrix_world@rig.data.bones[side+'UpperArm'].head_local).z-low[2]
                if not shoulder[0]<=z<=shoulder[1]:
                    raise ValueError(f'{key}: shoulder height {z:.3f} m')
        result[key]=dict(triangles=count, metres_xyz=dims.round(4).tolist(), meshes=len(parts))
    return result

extends RefCounted
# Small offline action registry. Scenario data cannot name arbitrary methods.
var tree
var ops={}
var probes={}
var failed=""
var samples=0
var waits=0

func open(api,group,start=true,settle=15):
    if api.is_online_mp() or api.is_in_match():return null
    tree=api.get_game().get_tree()
    for i in 12:await tree.process_frame
    var node=tree.get_first_node_in_group(group)
    if not node or api.is_online_mp():return null
    if start and not await node.start():return null
    if not await advance(api,settle):return null
    return node

func advance(api,frames):
    for i in frames:
        if not active(api):return false
        await tree.physics_frame
        waits+=1
    return active(api)

func active(api):
    return not api.is_online_mp() and api.is_in_match()

func run(api,action,p):
    if not active(api):return false
    var batch=p.get("ops",[]) if action=="sequence" else [{action:p}]
    if not batch is Array or batch.is_empty() or batch.size()>64:return false
    for cmd in batch:
        if not cmd is Dictionary or cmd.size()!=1 or not active(api):return false
        var key=cmd.keys()[0]
        var args=cmd[key]
        failed=key
        if key=="wait":
            if not args is Dictionary:return false
            var limit=int(args.get("frames",0))
            var probe=args.get("until","")
            if limit<1 or limit>7200 or (probe and not probes.has(probe)):return false
            var left=limit
            while left>0 and (not probe or not probes[probe].call()):
                var n=mini(4,left) if probe else left
                if not await advance(api,n):return false
                left-=n
            if probe and not probes[probe].call():return false
        elif not ops.has(key) or not args is Dictionary or not is_same(await ops[key].call(args),true):
            return false
    failed=""
    return active(api)

# Positions and state come from mod callbacks rather than engine internals.
func movement(members,targets,alive,position,moving,blocked,tolerance=.6):
    var row={"total":members.size(),"alive":0,"arrived":0,"stuck":0,"moving":0,"worst":0.}
    for i in members.size():
        var a=members[i]
        if not alive.call(a):continue
        row.alive+=1
        if blocked.call(a):row.stuck+=1
        var busy=moving.call(a)
        if busy:row.moving+=1
        if i>=targets.size():continue
        var delta=position.call(a).distance_to(targets[i])
        row.worst=maxf(row.worst,delta)
        if not busy and delta<=tolerance:row.arrived+=1
    return row

func snapshot(api):
    samples+=1
    var row={"ok":active(api) and failed=="","samples":samples,"wait_frames":waits}
    for key in probes:row[key]=probes[key].call()
    return row

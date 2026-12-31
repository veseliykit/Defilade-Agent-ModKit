extends SceneTree
# Run with Godot --headless --script .../tests/bridge_read.gd
var names={}
var objects={}
var api=self
var folder
func is_online_mp():return false
func get_se():return self
func get_tree():return self
func is_in_match():return true
func on(_key,_fn):pass
func write_json(file,data):
    var f=FileAccess.open(folder.path_join(file),FileAccess.WRITE)
    f.store_string(JSON.stringify(data))
    f.close()

func _initialize():call_deferred("test")

func complete():
    await process_frame
    await process_frame
    write_json("call-1.json",{"op":"stop","params":{},"nonce":"offline","seq":1})

func test():
    var base=get_script().resource_path.get_base_dir().get_base_dir()
    var bridge=load(base.path_join("modkit/live.gd")).new()
    folder=OS.get_temp_dir().path_join("modkit-check-"+str(OS.get_process_id())+"-"+str(Time.get_ticks_usec()))
    if DirAccess.make_dir_absolute(folder)!=OK:
        quit(1)
        return
    FileAccess.open(folder.path_join("call-1.json"),FileAccess.WRITE).close()
    complete.call_deferred()
    await bridge.serve(self,{"nonce":"offline","fixture":false,"idle":2},{"isolated":true})
    var ok=FileAccess.file_exists(folder.path_join("reply-1.json")) and FileAccess.file_exists(folder.path_join("ended.json"))
    for name in ["ready.json","call-1.json","reply-1.json","ended.json"]:
        DirAccess.remove_absolute(folder.path_join(name))
    DirAccess.remove_absolute(folder)
    print("Delayed command read and stop acknowledgement ",ok)
    quit(0 if ok else 1)

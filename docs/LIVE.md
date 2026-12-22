# Live development and performance checks

Version 0.6 adds a persistent Windows host for the [Godot integration](GODOT.md). Use a trusted full installation, a dedicated local workspace and the same user account throughout. Allow time for the first load and space for the staged pack. Close other benchmarks. The installed game, settings and release stay outside the workspace.

## One launch for several operations

Set $root to a private workspace with your own inputs. The example uses a copy of the synthetic files in examples. Set $game to the complete Defilade installation.

```powershell
modkit session start --root $root --game $game --idle 420
try {
    modkit session status --root $root
    modkit runtime camera --root $root
    modkit trace start --root $root
    modkit runtime load static.glb --root $root
    modkit trace stop --root $root --name import
    modkit trace analyze --root $root --name import
    modkit runtime tree --scope model --root $root --report
    modkit runtime properties 0 --scope model --root $root
    modkit runtime snapshot --scope model --name a --root $root
    modkit runtime validate --root $root --report
    modkit runtime capture --name review --root $root
    modkit runtime snapshot --scope model --name b --root $root
    modkit runtime diff --against a --name b --root $root
    modkit profile sample --scope model --frames 180 --rounds 3 --root $root --report
    modkit runtime unload --root $root
    modkit session reset --root $root
} finally {
    modkit session stop --root $root
}
```

Check each exit code. Use @/ for files in an external index. Only the staged process receives a copy. Runtime validation checks geometry, named nodes, skins and sampled clips on the current import. Optional --profile takes a runtime JSON profile. Use godot validate for driver or custom probe checks. The review camera uses the initial framing and first clip. Validation can leave a clip on its last sampled pose. A capture without a model reads the game viewport. Treat all images and logs as private.

The tree defaults to the game root. Numeric child indices such as 0/1/2 avoid exporting player names. Properties include local transforms and visibility where available. Tree limit defaults to 500. Diffs compare index paths, so insertion can shift many paths. A truncated diff warns. Selected probes common selection fields and returns exit 3 when this game mode exposes none. It does not infer a choice from a nearby unit.

The event recorder listens to nine SDK events. It retains relative time, type and object class only. Each trace starts empty, keeps up to 4096 records and reports overflow. Use trace events to poll. Stop before sampling. Reset frees the private preview and clears the trace. The running game and its loaded scripts persist until stop. Restart to replace a mod or fixture.

## Matched benchmarks

Use a fresh name for each comparison. The following fixture targets the full 0.1.261 build with DefiladeSE 1.1.3. It uses version-sensitive game methods and has no guarantee on other versions. Copy examples/sandbox.gd into the workspace. Set $mod to a trusted mod directory, for example an indexed @/mods/id path. Start with no other mods.

```powershell
foreach ($role in "baseline","candidate") {
    $extra = @()
    if ($role -eq "candidate") { $extra = @("--mod",$mod) }
    modkit session start --root $root --game $game --adapter sandbox.gd --timeout 200 @extra
    if ($LASTEXITCODE) { throw "Startup failed" }
    try {
        modkit runtime capture --root $root --name $role
        modkit benchmark $role --name test1 --root $root --warmup 120 --frames 360 --rounds 5 --report
        if ($LASTEXITCODE) { throw "Sampling failed" }
    } finally { modkit session stop --root $root }
}
modkit benchmark compare --name test1 --root $root --report
```

A trusted fixture is a local RefCounted script. Its prepare(api) runs once, can await frames and must return true. Its evidence(api) returns a dictionary with ok set to true and conditions containing reproducible identifiers, placement and settings. Add proof that the expected mod features loaded outside conditions. Record no private details. For each round, the start and end conditions must agree. Comparison also checks host version, device, bridge and fixture fingerprints, API version of DefiladeSE, camera, sample plan, viewport and unit counts. Inspect the two captures and mod-specific proof. Adapters define what they can establish. The check cannot verify every shader setting, pose or system load.

## Measurement boundaries

The sample temporarily disables automatic drawing, requests uncapped processing, advances the engine and calls force_draw(false) once per iteration. force_sync runs when available. Timings use monotonic wall-clock intervals in microseconds between forced frames after warm-up. FPS is the reciprocal of each round's average interval. Reported values are medians across rounds. P95 and P99 use nearest rank inside each round. The values describe offscreen throughput. Monitor refresh, swap and online play are outside the measurement.

Visible draw calls, rendered objects and primitives describe the chosen viewport. The GPU and CPU rendering timers are sampled via RenderingServer when available. The process, physics, node and memory monitors cover the entire host. Monitor counters are sampled every ten frames and on the last frame and can update slowly. Zeroes on an unavailable monitor provide no evidence of zero cost. Script self time is unavailable here. A model preview adds a viewport to the existing host, so compare matching host scenes. Include no preview when measuring the game. Use --report for distributions and inspect .modkit/godot/live for the paired receipts.

## Boundaries and recovery

The bridge runs in a separate staged process with redirected user data, a nonce, a monotonically numbered file queue, a single local client lock and no listening port. Only use trusted files. DefiladeSE, the game and supplied mods run as your user. The normal game can initialize Steam. The bridge stops on detection of an online match. Stay in single player. Idle limit is 30 to 1800 seconds, with a separate 300000-frame guard. Startup and requests use --timeout in seconds. A timeout does not cancel a request already being executed. Check status and stop when possible. A crashed session may block restart until expiry. The stop acknowledgement precedes final engine teardown. After processes exit, staged host folders s-* and logs are disposable private caches. Never distribute .modkit or a staged host.

In 0.7 use session clean --dry-run to count completed hosts. After inspecting their private logs, session clean removes only verified closed session folders older than ten seconds. It keeps the pack cache, paired receipts, captures, named snapshots and trace summaries. Crashed hosts without completion evidence are retained. The live sandbox example keeps the simulation running with pinned placements. Inspect the time field in the proof for every round. Use separate sessions and unique benchmark names. A pending marker prevents a failed new request from silently selecting an earlier successful sample.

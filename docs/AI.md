# Infantry AI on custom maps

Use this checklist for an offline mod that supplies its own walkable space. Keep tuning values and map-specific logic in the project.

## Resume with small queries

From the project directory, set $kit to the path of modkit.cmd and $game to your Defilade installation.

```powershell
& $kit engine explain ai --root . --game $game --brief
& $kit project map plan_path --root . --brief
```

The first command reads the project's learned bindings. For a new mod, inspect the installed engine snapshot and record the hooks used with `engine learn ai`. The second example uses a project symbol. Substitute the actual order entry point. Register the affected scripts, adapter and scenario in the project's `modkit.intel.json` under `components.ai`. Refresh the index after moving files. Repeat the engine check after a game update.

## Trace one order

1. Record actor ID, team, layer, goal, queue length, distance to next corner and whether the native controller has a target. Distinguish an invalid path from a valid one suppressed by combat, a hold or a formation reservation.
2. Keep graph points in one coordinate system. Convert at physics, native event and camera boundaries. Check the collision shapes of a visual obstacle and the soldier capsule. Query low and high rays, including the lateral footprint, and sample ground support. Recheck after the next physics step on build or demolition.
3. For small temporary solids, test visible corners with clearance. Keep the final point fixed. When the gap is sealed try another graph branch or wait for a change. Avoid rounding the corner until the next edge is clear. Never teleport a soldier through a failed sweep.
4. Check whether the native planner actually has cover points on this layer. When implementing local cover, reserve destinations, check visibility from the threat and from standing height, respect exact player orders, release on transition and restore posture. Observe the actual position and pose separately from the assignment.
5. Constrain attackers to observable targets. Test escorts, unloaded and returning cargo, rally after losses and the removal of empty groups. Count arrivals, losses and stuck agents separately.

## One bounded match

Use a project adapter and the reusable scenario runner. Exercise open and blocked routes, introduce a blocker during travel, then test the escort and unescorted cases with the same positions. Record phases and physical outcomes separately. Save the report before another run. Use `scenario replay` for updated assertions on recorded fields. Replay does not execute changed code.

For custom FX check camera layers, visibility in the frustum, event position, native voice allocation and cleanup. An event counter cannot establish perceived loudness or picture quality. Keep FX separate from damage.

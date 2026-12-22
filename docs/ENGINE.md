# Engine Intelligence • 0.5

## Capture and review

Use a dedicated local workspace for each game and mod combination. Follow the [Windows host setup](GODOT.md). Set `$game` to the trusted full installation, `$release` to your own external mod release and `$root` to a separate writable directory.

```powershell
modkit index --root $root --source $release
modkit engine snapshot --root $root --game $game --dry-run
modkit engine snapshot --root $root --game $game --reuse --report
modkit engine inspect --root $root
modkit engine search camera --scope game --kind method --root $root
modkit engine inspect sdk.get_camera sdk.get_vehicles sdk.register_hotkey --root $root
modkit engine events --root $root
modkit engine related sdk.get_camera --root $root
modkit engine capabilities --root $root
modkit compatibility report --root $root --report
```

Only capture needs the installed game. The command uses a temporary copy, the real renderer and a separate user directory. It requires the startup game scene outside a match. The source index is needed only for compatibility. The SDK and game location can also be configured as described in the Godot guide.

The runtime collects method and signal names, argument names and types, default argument counts, return types and property types. It visits loaded scripts attached to the game node and its descendants. It also inspects the SDK instance and direct native members of eight Godot classes for camera, input, node and viewport tasks. The event list comes from the installed SDK's built-in event comments. A documented event is not evidence that it fired. These results exclude property values, script bodies, default argument values, unloaded resources and live match state.

## Working from a snapshot

- `engine snapshot` starts a fresh capture. Use `--reuse` to skip startup when the current snapshot verifies, the game file sizes and timestamps match, and the SDK and bridge digests match. A cache hit reports the original status. It gives no new assurance about the current game process. Force a fresh capture after updates. Use `--refresh-pack` when replacement data may retain the same timestamps and size.
- `engine inspect` returns the version and inventory counts. With `--report` it includes history and base classes. Pass up to 40 exact names or qualified IDs to retrieve declarations together. Missing names generate warnings. The default page contains eight matches. Use `--offset N --limit N` up to 40 results. Detailed query reports contain all matches.
- `engine search TEXT` matches qualified IDs without case sensitivity. Use `--scope sdk|event|game|godot` or `--kind method|property|signal|event`. Use `engine events [TEXT]` to filter SDK events only.
- `engine related TEXT` includes name, signature and base class matches. An exact method name or identifier also links the argument and return types to the selected Godot classes. The via field explains each match. These links indicate possible relationships, not a traced call graph.
- `engine capabilities` checks a fixed set of SDK and event declarations for common integration tasks. Verify semantics and access permissions separately.
- `engine diff` compares the current inventory to the previous distinct capture. Use `--snapshot ID` and `--against ID` to select other versions by the ID from inspect. Both selectors also accept current or previous. Repeated identical captures preserve history. Diff includes additions, removals, signature changes, base class differences and version metadata. Unobserved startup declarations may reflect loading order. One baseline cannot establish a change.

Qualified identifiers use sdk.NAME, event.NAME and OWNER.KIND.NAME for game and Godot entries. Private or internal declarations may be visible. Duplicate equal declarations collapse. Different signatures sharing a name receive deterministic numbered suffixes. A question mark marks optional parameters. API records are private, content-addressed JSON in `.modkit/engine/`. No cache is uploaded. Never publish this directory or include it in a mod release.

## Review a mod after an update

```powershell
modkit engine snapshot --root $root --game $game --report
modkit engine diff --root $root --report
modkit index --root $root --source $release
modkit compatibility check --against previous --root $root --report
```

Review the snapshot ID before comparing. If the previous capture is identical there may be no older baseline. Reindex after changes to the mod. The scanner verifies the indexed GDScript set and content hashes before analysis. It recognizes direct calls on the receiver named api, with `--receiver NAME` to choose another identifier, and literal subscriptions on that receiver's on method. A missing SDK symbol fails. Changed signatures, missing events, dynamic subscriptions and unobserved requirements need manual review. With no recognized sites the result is inconclusive. The report includes script paths, lines, direct hits and transitive consumers from the source graph. The report subcommand also lists up to twenty used symbols in the compact output.

For callbacks, dynamic lookups and other uses the scanner cannot infer, create a private `modkit.engine.json` in the workspace. Use exact indexed script paths and declaration IDs.

```json
{"requires":{"mods/sample/view.gd":["sdk.get_camera","event.match_ended","godot/Camera3D.property.fov"]}}
```

The check cannot prove type correctness, call arity, camera ownership, network compatibility or behavior in a running match. Aliases, chained lookups, reflection, custom events and namespace collisions require review. The dependency graph is static. Follow with the [runtime checks](GODOT.md) and a controlled single-player test. A first-person control prototype still needs input capture, target validation, camera restoration and cleanup on destruction or match end.

[Benchmark and constraints](../results/ENGINE-0.5.md)

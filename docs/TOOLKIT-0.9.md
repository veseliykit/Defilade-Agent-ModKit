# ModKit 0.9.2 · working with a mod

## 0.9.0 · Engine knowledge

Use the full Windows game with DefiladeSE. Set `$root` to an authoring workspace outside the game. A release-only workspace can use a separate writable root and an external source. Set `$game` to the trusted installation. No command here installs a mod or joins multiplayer.

```powershell
modkit engine snapshot --root $root --game $game --reuse --script scripts/units/soldier_class.gd
modkit engine search Kind --kind enum --limit 3 --root $root
modkit engine inspect game/scripts/units/soldier_class.gd.enum.Kind --root $root
modkit engine learn infantry --ref game/scripts/units/soldier_class.gd.enum.Kind --note "Record the tested behavior here" --example mod/main.gd --evidence checks/result.json --game $game --root $root
modkit engine explain infantry --limit 2 --game $game --root $root --brief
```

Use actual paths for the optional example and evidence. The note is an author observation. Its attachment is fingerprinted. Attaching a file does not establish that a check passed. The private file `.modkit/engine/knowledge.json` retains historical notes, declared IDs and attachment digests. Avoid secrets. Repeating an identical note on the same host and snapshot is idempotent. Learning accepts up to 32 exact declaration IDs. Explain falls back to substring search before the first note. Use `--report` for full history. A changed declaration, snapshot, recorded host or attachment marks the observation for review. A host mismatch returns an inconclusive check and prevents new notes. Supply `--game`, MODKIT_DEFILADE or the local game preference for this check. Otherwise host is unchecked. Explain never launches a process.

Snapshot checks installation stamps, SDK and inventory script with `--reuse`. Provide up to 64 trusted paths relative to res:// under scripts/. The list replaces the previous selection and persists when omitted. This loads script resources in the isolated host. No class instance or match is required. The index represents named integer dictionaries of up to 512 entries as enum candidates. Confirm intended semantics through the API. Failed resource requests do not replace the last snapshot. On update compare `engine diff` and `compatibility check --against previous`. A broader capture also produces additions even with no game changes.

## 0.9.1 · Project map

```powershell
modkit index --source mods/my_mod --root $root --brief
modkit project map movement.gd --root $root --depth 1 --limit 4 --brief
modkit project map issue_order --root $root --report
```

Reuse the same source per workspace. Run index once after upgrading or editing. Unchanged files use their cached records. The query checks GDScript membership and stamps. For a strict rescan use `index --full`. The map reports callers, dependencies, tests, functions with line numbers, and event subscriptions. Depth controls traversal of file edges. Calls are direct and have the form `[caller file, enclosing function, line, receiver, method, callee file, evidence]`. Binding means a local load or class, alias means a shared receiver inferred from a unique constructor destination, name is an unconfirmed unique-method hint. Name alone does not add a dependency. A call with multiple possible destinations is omitted. Parsing is conservative and line-based. Dynamic keys, complex expressions and runtime injection need author links. Add components, tests and explicit edges in `modkit.intel.json` as described in [INTELLIGENCE.md](INTELLIGENCE.md). The limit and offset apply to each group. Use `context function` for the relevant source.

## 0.9.2 · Scenario runner

Use one trusted local DefiladeSE mod without external dependencies and a trusted GDScript adapter supplied explicitly on the command line. The adapter defines the mod vocabulary. The toolkit does not interpret code from JSON. A fixture already providing prepare and evidence works for observation-only steps. Implement step only for game-specific commands.

```gdscript
extends RefCounted

func prepare(api):
    # Call your existing offline setup here. Return true only in the match.
    return api.is_in_match() and not api.is_online_mp()

func step(api, action, params):
    # Allowlist specific commands. Never dispatch arbitrary methods by name.
    match action:
        "observe":return true
        _:return false

func evidence(api):
    return {"ok":api.is_in_match(), "count":api.get_soldiers().size()}
```

```json
{
  "name":"smoke",
  "steps":[
    {"id":"start","expect":{"match":true}},
    {"id":"later","action":"observe","frames":60,"expect":{"proof.count":{"min":1}}}
  ]
}
```

```powershell
modkit scenario plan smoke.json --root $root
modkit scenario run smoke.json --root $root --game $game --mod mods/my_mod --adapter checks/adapter.gd --brief --report
modkit scenario replay smoke.json --from-report .modkit/reports/scenario-run.json --root $root --brief
```

Run starts a private host, prepares once and closes it after all steps. Use a single compatible sequence. State persists between steps. Each action can receive an optional JSON object under params. The adapter may await frames and must return true. The optional frames count adds physics frames after the action. Each checkpoint records match, soldiers, vehicles and the adapter dictionary under proof. Report JSON-safe data and keep proof within 16384 characters. Use 1–64 unique steps, 0–7200 frames and 1–64 assertions per step. Values are exact strings, booleans, numbers or inclusive min/max objects. Missing evidence is inconclusive, wrong values fail. Only the selected keys are compared. Capture results under a stable file name before another run overwrites the standard report. Plan and dry-run do not exercise gameplay. Replay applies current assertions to historical observations only. It rejects changes to actions, parameters, step IDs, their order or timing. Preserve the original status when reporting results.

See [LIVE.md](LIVE.md) for private host cleanup. Use [IMPACT.md](IMPACT.md) to distinguish CLI output from full task token accounting.

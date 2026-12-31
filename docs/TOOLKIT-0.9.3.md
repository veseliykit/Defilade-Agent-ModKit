# Reusable offline scenarios · 0.9.3

A suite groups compatible cases in one offline match. The adapter starts once. State carries over. Let each case prepare and release its own resources or keep dependent steps in one case. Use separate runs for incompatible maps, starts or adapters.

## Planning

Write a suite such as `{"name":"smoke","cases":["tests/motion.json","tests/menu.json"]}`. Case paths are project-root relative. Each case is a normal scenario. Steps receive the case name as a prefix in the combined report. Classic single scenarios still work.

```powershell
modkit index --source mods/example --root . --brief
modkit scenario plan tests/suite.json --changed movement.gd --root . --brief
modkit scenario run tests/suite.json --changed movement.gd --mod mods/example --adapter tests/checks_adapter.gd --game $game --root . --brief --report
modkit scenario replay tests/suite.json --changed movement.gd --from-report .modkit/reports/scenario-run.json --root . --brief
```

Define each component's files and tests in modkit.intel.json. The index must be current. Repeat --changed with index-relative source paths or use --indexed-changes for the last index delta. Indexing again replaces that delta. Selection follows reverse dependencies and intersects the suite with component tests in suite order. Unknown files or empty selection fail explicitly. Omit filters to run the full suite. Replay requires the same compiled sequence. Replay assesses saved observations only.

## Trusted adapter

The bridge stages checks.gd with the explicit adapter. In prepare, call `kit=api.load_script("checks.gd").new()`. Register project Callables in kit.ops and kit.probes. The optional helper `await kit.open(api,"my_mod")` expects a group node whose start method returns true. Mods with their own entry procedures can set kit.tree from api.get_game().get_tree() and keep their startup logic.

```gdscript
func step(api,action,p):
    return await kit.run(api,action,p)

func evidence(api):
    return kit.snapshot(api)

func failure():
    return kit.failed
```

Operations receive a Dictionary and must return true on success. Probes take no arguments and return JSON-safe data. Only explicitly registered actions are callable. Keep observations compact. The optional movement helper counts living, moving, stuck and arrived members from callbacks supplied by the adapter. Pair members and targets in the same order.

```json
{"name":"motion","steps":[{"id":"walk","do":[{"spawn":{"count":3}},{"order":{"waypoint":"east"}},{"wait":{"until":"idle","frames":900}}],"expect":{"proof.arrived":3,"proof.stuck":0}}]}
```

Each do list compiles into one sequence action. The wait bound is 1–7200 physics frames. With until, the registry checks the named probe at intervals of at most four frames and stops early on success. Without it, the full delay applies. Keep the host timeout large enough for each step. A suite allows up to 64 combined steps with up to 64 operations per step. Checks stop outside an offline match. The registry does not evaluate code from JSON. Only use trusted adapters and mods.

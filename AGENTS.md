# Agent playbook

Use the installed `modkit` command or the checkout's `modkit.cmd` launcher. Commands below assume a PowerShell session with `$root` set to the authoring workspace. Set it to `examples` for the supplied case. Pass file arguments relative to that root, using forward slashes inside JSON.

## Session discipline

Use `session start --audio` for interactive play or `scenario run --audio` to test the system playback driver. Without this flag both remain silent (Dummy). A playing stream alone does not establish audibility.

For repeated offline scenarios prefer [a project adapter and a suite](docs/TOOLKIT-0.9.3.md). Extend the kit only when a missing reusable capability has a concrete consumer. Keep mod-specific behaviour in the project.

For planned edits use `modkit project impact --file PATH --root $root --brief` or append `--focus PATH` to a review containing a project check. After edits use `review run` directly to reuse successful checks. Read `project impact` before advancing a baseline if the full change graph is needed. Use `review plan` only when the forecast would affect a decision. A final build still performs full validation. See [impact and reuse](docs/IMPACT.md).

When the project defines a recurring set of checks, use `modkit review run review.json --root $root --brief` and request individual results with `modkit review show KEY --root $root`. The review saves its full report automatically. Check the latest run status before recalling evidence. Keep project-specific rules in the authoring workspace. See [review commands](docs/REVIEW.md).

1. Run `modkit doctor` when the environment changes. Read the compact response first. Check only tools needed for the planned operation.
2. On handoff, run `modkit project inspect --root $root`. Use `modkit project validate --root $root --changed-only` for subsequent edits. Avoid collecting source trees, dumping GLB data or regenerating one-off inspection scripts.
3. The first four issues appear on stdout. If needed, rerun with `--report` and query only the relevant property of the saved JSON. Never paste entire logs or real dialogue into agent context.
4. Address input errors before interpreting downstream motion checks. Exit 3 requires a missing capability or missing evidence to be resolved. Exit 0 can contain warnings. A successful dry run establishes a plan or preflight only.
5. Keep author-owned sources separate from `.modkit`. Check the configured roles, tolerances, attribution and visual intent with the human author. Do not silently relax a rule or add a new file to a release to force a pass.

## Record real development tasks

Local metrics are on by default. Keep them enabled during development. For each task choose a short, stable non-sensitive label and set `$env:MODKIT_TASK` for the duration of the task, or pass `--task LABEL` on every invocation. Use a separate label for experiments. Query `metrics --task LABEL --root $root` at handoff. Include failed calls in the review. Compare equivalent work and report actual timings. Do not equate counted output tokens with billed tokens.

## Work with a game API

Read [engine discovery](docs/ENGINE.md). Use `engine snapshot --reuse` with the correct full game and workspace at the beginning of a task. After a game update capture again without reuse. Check `engine diff` and `compatibility check --against previous` only when two distinct snapshots exist. Group exact lookups in one `engine inspect` request. Use `engine related` for unfamiliar types and `compatibility report --report` for file and line evidence. The index represents startup declarations. Confirm behavior and lifecycle in an isolated runtime test.

## Read an existing release

For external sources, set `$root` to a separate private folder outside the game and mod. Set `$release` to the absolute folder to inspect. Use a fresh workspace for each source. Do not initialize a project inside someone else's release.

```powershell
modkit index --root $root --source $release --validate-assets
modkit context changes --root $root
modkit context table.glb --root $root
modkit context dependencies table.glb --transitive --root $root
modkit index --root $root --validate-assets
```

Substitute actual file names. Start with `context search <symbol>`, then request `context function <file> <symbol>`. Use `context history <component>` before changing an earlier design decision. Record only agreed notes using `decision add`. After editing refresh the index once and read changes immediately. Check the relationship evidence before relying on an inferred edge.

Use `diagnose <log> --baseline <older-log>` to group repeated errors. Verify the first indexed frame against current source. Avoid treating a logged frame as proof of causation. Read `metrics --last 10` to check the latest task window. Always supply the correct `--root`. See [query examples](docs/INTELLIGENCE.md).

## Blender workflow in 0.3

Run `blender inspect` on the selected source. For a separate indexed release use `@/relative/path.glb` with the private workspace root. Use `--object` to check the parent and local coordinates. Choose a [documented recipe](docs/BLENDER.md) before generating any custom script. Preflight with `--dry-run`, apply in the private workspace and inspect the validated candidate. Use `blender compare` against its input for any visible edit. Review the sheet, clearances and animation. Keep exported copies separate from the author's release. Use `blender batch` for independent jobs and inspect individual failures in the local report. A cached receipt is not a new game test.

## 1. Add an articulated vehicle

Identify the root, fixed frame, moving nodes, mounting points, allowed contacts and direct animation targets with the author. Start from `examples/rotor.json` or `examples/bake.json`. Give the new asset its own profile, file-list entry and source relationships in `modkit.json`. Adapt these example paths to the new vehicle.

```powershell
modkit asset inspect static.glb --root $root --report
modkit asset prepare static.glb --profile bake.json --root $root --dry-run
modkit asset prepare static.glb --profile bake.json --root $root
modkit animation validate .modkit/assets/static.glb --profile rotor --root $root --report
```

Check travel direction, visible seams and attachments in the authoring application. The agent or author must deliberately stage the reviewed output in the intended mod folder. The toolkit never promotes a generated model automatically.

## 2. Diagnose an incorrectly exported model

```powershell
modkit animation inspect contact.glb --root $root --report
modkit animation validate contact.glb --root $root --profile rotor --report
$report = Get-Content "$root/.modkit/reports/animation-validate.json" -Raw | ConvertFrom-Json
$report.details.evaluation.events | Select-Object -First 3
```

The contact fixture fails on Rotor/Stop at frame 15. The drift fixture reports unintended motion and a broken loop. If a target is missing, compare `details.targets` with the profile first. For an intermittent failure, increase sampling in an explicit profile copy. Review the named frame before changing geometry. Repeat validation against the repaired export.

## 3. Prepare recordings

```powershell
modkit voice check voice.json --root $root --report
modkit voice prepare voice.json --root $root --dry-run
modkit voice build voice.json --root $root --report
```

Use the manifest supplied by the recording owner. Check coverage, duplicate PCM and slot durations. Ask the author to resolve ambiguous mapping or recording quality. Build includes preparation, so a separate preparation run is useful only for listening review. Use the current `.modkit/voice/outputs.json` to select artifacts. Listen to transitions before staging them.

## 4. Verify models in the full game

Read [runtime setup](docs/GODOT.md) before the first launch. Choose a separate writable workspace, keep the full game and SDK external and use only trusted adapters. Check local disk space before staging the private pack. Keep a clean doctor result to distinguish host shutdown messages from asset faults. Start with a batch and inspect the saved report. Take a preview when a visual question remains.

```powershell
modkit godot doctor --root $root --dry-run
modkit godot batch godot-batch.json --root $root --report
modkit godot preview mods/lab_unit/table.glb --root $root --phase 0.25
```

For external releases use indexed `@/` asset paths. Use the user's approved mod and explicit probes when runtime behavior comes from scripts. Confirm that marker counts and motion checks correspond to the task. Do not equate loading an isolated asset with a successful match.

## 5. Validate and package a release

```powershell
modkit project validate --root $root --changed-only
modkit build --root $root --dry-run
modkit build --root $root --report
modkit verify --root $root
```

Stop on failure and review warnings. Both build invocations read the full approved payload. Use the dry run for release review. Verify the SHA-256, file list, asset permissions and installed SDK requirements. The owner chooses deployment and performs match tests separately. Keep cache files, diagnostics, recording data and unapproved source files private.

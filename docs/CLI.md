# Command and JSON reference

[0.9 command guide](TOOLKIT-0.9.md) covers `engine learn`, `engine explain`, `engine snapshot --script`, `project map`, `scenario plan`, `scenario run` and `scenario replay`.

## Command surface

[Impact and reusable checks](IMPACT.md) explains the review commands. Add `--brief` to opt into [compact JSON](brief.schema.json). The default output schema remains unchanged.

Use `modkit <command> --root <workspace>`. The root defaults to the current directory. Paths passed as arguments resolve against the root unless absolute. For asset and animation commands the optional profile may be a JSON file or a key in the project's `profiles`. A file takes precedence. Without an override, ModKit checks the project mapping for that asset and then the profile named `default`. The built-in checks apply when no profile matches.

| Command | Reads and checks | Persistent writes |
|---|---|---|
| `project impact [--file PATH]` | Current changes or a projected dependency closure | No new project baseline |
| `review plan FILE` | Predict receipt hits and scheduled work | No new receipts |
| `review run FILE [--fresh] [--focus PATH]` | Execute a list and reuse valid results | Reports, receipts and nested validation cache |
| `review show KEY` | Recall one result from the last completed run | Optional report |
| `metrics transcript FILE` | Explicit visible task events, tokenized locally | Optional counts report |
| `engine snapshot [--reuse]` | [Runtime API inventory](ENGINE.md) from the private full game | .modkit/engine and private game pack |
| `engine inspect / search / events / related / capabilities / diff` | Saved declarations and changes | None by default |
| `compatibility check / report` | Indexed GDScript consumers, expectations and optional API baseline | None by default |
| `godot doctor / inspect / validate / batch / preview` | [Full game checks](GODOT.md) in a private Windows process with DefiladeSE | .modkit/godot pack and preview PNGs |
| `blender inspect / preview / compare / apply / batch` | [Background Blender jobs](BLENDER.md) including inspection, isolated edits, renders and comparisons | .modkit/blender plus per-job receipts |
| `index [--source DIR] [--full] [--validate-assets] [--trust-stat]` | File fingerprints, symbol spans, edges and optional structural checks | .modkit/intel.json |
| `context [get] KEY` and other queries | Indexed components, definitions, changed files, consumers, decision history | None by default |
| `decision add KEY NOTE` | Indexed file revisions and a short author note | .modkit/decisions.json |
| `diagnose LOG [--baseline OLD | --previous]` | Godot or Blender log, optional frame attribution | Local occurrence counts by fingerprint |
| `metrics [show | enable | disable]` | Local measurements and optional window comparison | Enable and disable update .modkit/measurement.json |
| `doctor` | Python, discoverable tools and validator version | None |
| `project init --mod mods/<id>` | Existing staging folder, or starter paths for a future mod | New modkit.json only. Refuses replacement. |
| `project inspect` | Manifest, structure, hashes, references, units, factions, changed files | None by default. Detailed inventory via report. |
| `project validate [--changed-only] [--trust-stat]` | Current structure, dependencies and asset profiles | .modkit/index.json |
| `asset inspect <glb>` | Bounded GLB header, JSON, object and primitive statistics | None |
| `asset validate <glb> [--profile <profile>]` | Profile, optional Khronos checks, Blender when evaluated rules apply | None |
| `asset prepare <blend-or-glb> [--profile <profile>]` | Blender export, optional rigid bake, exported GLB checks | .modkit/assets/&lt;stem&gt;.glb |
| `animation inspect <glb>` | Clip and direct target counts, optional travel period | None |
| `animation validate <glb> [--profile <profile>]` | Asset checks plus Blender sampling and loop check by default | None |
| `voice check <manifest>` | Recording inventory, slot rules, durations and coverage | None |
| `voice prepare <manifest>` | Inventory plus configured FFmpeg preparation | .modkit/voice/prepared and outputs.json |
| `voice build <manifest>` | Preparation plus assembly and decode check | Prepared files, .modkit/voice/banks and outputs.json |
| `build` | Full project validation, release packaging and member verification | Index, ZIP, checksum and entry report under .modkit |
| `verify` | Compare the release with current source membership, file hashes and checksum | None |

`--json` is accepted for explicit agent calls. The default response is already JSON. `--report` adds a full local record at `.modkit/reports/<command-with-hyphens>.json`. A later call with the same command replaces its previous detailed report. Early argument or execution failures may have no report. `--dry-run` prevents persistent writes. Preparation dry runs plan the output without rendering or exporting. A build dry run still performs full validation. Do not combine a report write with a dry run.

See [index, diagnostics and measurement options](INTELLIGENCE.md). Local counters are enabled by default since 0.3. The writes column describes command-specific files. A measured command also appends metadata to `.modkit/metrics.jsonl`. Use `--no-measure` for one read-only inspection or `metrics disable` for the whole workspace. Metrics queries and dry runs never append events. Supply `--task LABEL` consistently to filter the measured workload. `--measure-tokens` explicitly requests a local tokenizer.

## Response contract

[Machine-readable schema](output.schema.json) applies to stdout. Except for help, read a single UTF-8 JSON object. The following example illustrates a missing input.

```json
{
  "schema": "1.0", "command": "asset inspect", "status": "failed",
  "code": "input.missing", "exit": 1, "metrics": {}, "count": 1,
  "issues": [{
    "status": "failed", "code": "input.missing", "rule": "input.missing",
    "file": "missing.glb", "object": null, "expected": "file",
    "observed": null, "measurements": {}, "action": null
  }], "report": null
}
```

| Status | Exit | Agent action |
|---|---:|---|
| passed | 0 | Requested operation completed within the stated scope. Check dry_run and sampling limits. |
| warning | 0 | Review findings. Optional format validation can be absent, or recordings may need tempo adjustment. |
| failed | 1 | Correct the input, rule or packaging error before proceeding. |
| failed | 2 | Correct command syntax. |
| skipped | 3 | No applicable data or an optional doctor capability is missing. |
| inconclusive | 3 | Resolve environment, sampling or stale-source uncertainty. |
| inconclusive | 4 | Unexpected internal error. Retain a minimal reproducible fixture. |

The most severe issue determines status, ordered failed, inconclusive, skipped, warning and passed. The first code is the headline. Use stable rule identifiers in automations. `count` counts all issues. The compact array includes at most four, with long values shortened. Null denotes an unavailable or irrelevant field. The full report includes unabridged findings and `details`. Its shape varies by command. Use the compact schema for automation.

- Asset metrics include triangles, primitive vertex counts, images, materials, targets and clips. Detailed records contain object names by index, target names, primitives, roles and Khronos messages.
- Evaluated metrics include sample count, interval, classification counts and maximum endpoint displacement. Detailed evaluation contains frame positions, travel mapping, displacement by object, gaps and event rows ordered as rule, object, frame and observation.
- Project metrics count changed, affected, processed, reused and hash-reused files. The report includes hashes, edges, source mappings, file types and individual GLB results.
- Voice metrics report unique expected files, ready files, ready slots and duration of readable unique input paths. Details contain per-file PCM fingerprints and per-bank coverage. Slot readiness is a preflight measurement. Check assembly status separately.
- A successful build reports archive path, SHA-256 and verified member count. The adjacent release JSON records the expected hashes by archive path. Verification checks the separate checksum and current files.

## Cache discipline

The validation index stays outside the mod tree. Inspections compare against the last validation or build and do not advance the baseline. Each run enumerates the selected mod and declared sources only. By default file contents are hashed, even when timestamps match. Incremental mode skips GLB parsing, validator execution and Blender evaluation for unchanged, previously usable results. The cache key includes input digest, effective profile, implementation bytes, Blender executable path and metadata, and the validator version. Changes propagate to declared dependents. Failed or incomplete checks rerun.

`--changed-only --trust-stat` also permits reusing a payload hash when size, modification and change timestamps and file identity match. Use it only on a trusted local filesystem. Preserved metadata can conceal modifications. Source relationships still use content hashes. Script reference checks and manifest validation run every time. Full builds always bypass asset reuse. The cache is disposable local state. Recreate it after moving a workspace or changing an environment without a version change.

# Source context and measurements in 0.2

## Open a release without writing to it

Choose a separate private folder for ModKit. Pass an absolute source path the first time. The following PowerShell session uses the synthetic examples included here.

```powershell
$root = "$PWD/workspaces/lab"
modkit index --source "$PWD/examples" --root $root --validate-assets
modkit context table.glb --root $root
modkit context dependencies table.glb --transitive --root $root
modkit decision add table.glb "Keep the rotor test separate from the contact fixture." --root $root
modkit context history table.glb --root $root
modkit index --root $root
modkit context changes --root $root
```

With `--source`, the root must be outside the source. The root holds the private index and reports. The index remembers the absolute source until you discard the workspace. Without an explicit source or prior snapshot, indexing reads the root itself and writes under its hidden .modkit folder. Use the external form on a release or installation. Other commands such as project initialization and packaging retain their own root semantics. Never point them at an installed mod.

## Index and cache

- `index` discovers supported source and data files, hashes new or changed files, records definitions and rebuilds relationships. It compares with the last completed index in this workspace. Run `context changes` immediately after indexing. The next update advances the comparison. The affected list follows reverse edges in both snapshots to include consumers of deleted files.
- `index --full` refreshes all hashes and definitions. `--validate-assets` adds generic structural checks on all indexed GLBs. These use the existing GLB reader and optional Khronos integration. They do not execute gameplay, sample animation or apply authored project profiles. Use `project validate` for the release contract and `animation validate` for a motion profile.
- With asset checks enabled, each GLB is hashed by default. A check can be reused only for matching content, matching validation environment and a prior passing or warning result with Khronos evidence. Skipped validators and failures require a new check. Cached warnings remain visible. Add `--full` to force every check. Add `--trust-stat` only for trusted local working files when speed matters. Matching size, timestamps and file identity can hide edits. This option is incompatible with `--full`.
- Ordinary incremental indexing relies on those attributes for non-GLB files, and also for GLBs when validation is off. Requesting a definition verifies that file's digest. File cards and dependency queries check selected file attributes. Searches, graph edges, history and log attribution use the last snapshot. Refresh after changing inputs. Last check results can predate an index refresh.
- The scanner skips hidden paths, build, dist, logs, venv, node_modules, Python caches and package metadata. It refuses file links and junctions in the scanned tree. Archives are excluded. [The scanner](../modkit/intelligence.py) defines the extension list. Source parsing is limited to 4 MiB per file. Large or unparsable sources produce warnings. Python uses the AST. GDScript uses indentation, class declarations, masked strings and continued lines, including embedded shaders. Text files with a GDScript header are candidates. Simple JavaScript function declarations may be recognized. This is a static outline with limited language support.
- File edges may come from project dependencies, generated relationships, quoted filenames, simple Python imports or literal model lookups. A bare name fallback requires a unique basename. Dynamic paths, nested imports and runtime overrides may be absent or misidentified. Use the index report to check edge origins. Add explicit edges when a runtime relationship matters.

## Queries

Each example below assumes the named source exists. Paths use forward slashes relative to the indexed source.

| Command after modkit | Result |
|---|---|
| `context get rover` or `context rover` | Related files, symbols, dependencies, consumers, check status, annotations and recent decision |
| `context search rotate` | Case-insensitive symbol substring, total and first eight hits |
| `context function rover.gd Rover.rotate --offset 0 --limit 40` | File, qualified symbol, inclusive start and end line numbers, source page and continuation flag |
| `context class tools.py Exporter` | Class source using the same pagination |
| `context dependencies rover.gd [--transitive]` | Dependencies and consumers outside the selection, with cycle protection |
| `context changes` | Added, removed, modified and affected paths |
| `decision add rover "Reviewed the new pivot"` | Local note of up to 500 characters tied to indexed file revisions. Consecutive identical notes on the same revision collapse into one entry. |
| `context history rover` | Last three notes, with complete entries in the report |

A key matches an exact relative path, a named component, or files with a matching basename or stem. Use an exact path and qualified symbol when ambiguous. Definition pages default to 40 lines, with a maximum of 200. Offsets start at zero. The full report includes the entire requested definition. Use reports only when appropriate for the source's visibility.

An optional `modkit.intel.json` in the workspace root can enrich the index. The following example matches the included fixture.

```json
{
  "components": {
    "drive": {
      "files": ["mods/lab_unit/table.glb"],
      "tests": ["animation validate mods/lab_unit/table.glb --profile rotor"],
      "issues": ["Review clearance after changing the support"]
    }
  },
  "edges": {"mods/lab_unit/table.glb": ["rotor.json"]}
}
```

Reindex to refresh these annotations. File paths in this overlay must exist. Test and issue entries are author notes. The CLI never runs commands from these fields.

## Godot and Blender logs

```powershell
modkit diagnose $log --baseline $olderLog --root $root
modkit diagnose $log --previous --root $root --report
modkit diagnose --latest --logs $logDirectory --root $root
```

Use one log or the most recently modified .log in a selected directory. Without `--logs`, latest searches the workspace logs folder. Comparison uses either an explicit older file or the previous successful parse of the same log path. Logs are read in full. History retains only fingerprint counts. Repeated diagnostics are grouped by severity, normalized message, selected frame file and line. Counts distinguish new, existing and cleared groups. A cleared fingerprint means it was absent in this input. Line changes or log rotation can also produce this result.

Errors rank before warnings. The parser prefers an indexed frame, using the innermost matching Python frame for Blender. It reports the enclosing symbol where possible. Frames are evidence for inspection. No cause is inferred from frequency alone. Unresolved filenames have no symbol attribution. Common Godot messages, stack locations and Python exceptions are supported. Output formats vary. Unrecognized or incomplete evidence can be inconclusive. The parser cannot prove a game session succeeded. Exit 1 reports an error even if it already existed.

## Local measurements in 0.4

```powershell
$env:MODKIT_TASK = 'rotor-review'
modkit index --root $root --validate-assets
modkit index --root $root --validate-assets
modkit metrics --command index --last 1 --compare-previous --root $root
modkit metrics --root $root --report
modkit context table.glb --root $root --no-measure
Remove-Item Env:MODKIT_TASK
```

Measurement is on by default for new workspaces. An explicit setting from 0.2 is honored. Use `metrics enable` or `metrics disable` to persist a preference. Disable keeps earlier entries. The per-call `--measure` flag works even when continuous measurement is disabled. Use `--no-measure` to suppress a single event. Metrics commands, dry runs and unsuccessful argument parsing produce no events. The counters cover ModKit CLI activity only.

Set `MODKIT_TASK` or pass `--task LABEL` to group related calls. Query the same label with `metrics --task LABEL`. Only a hashed identifier is retained. Without a filter the summary includes old unlabelled calls and all tasks. Task labels are for grouping and provide no access control. Counters stay in the workspace.

- A JSONL row stores command type, a truncated hash of normalized arguments, UTC time, elapsed milliseconds, status, issue count, UTF-8 argument bytes and stdout bytes including LF. Arguments are joined with single spaces for sizing. Rows omit raw arguments, paths, prompts, snippets and diagnostic text. Request hashes allow correlation within local records. Treat these records as private.
- Timing starts at CLI main and ends after response serialization, before event persistence or stdout delivery. Imported module startup, optional token counting, shell overhead and agent time are outside it. Use the benchmark for whole-process timings.
- `checked` counts reported asset checks and individual asset or animation validation attempts. `cache_hits` counts reused validation results. `index_hits` counts reused file records or hashes. `hashed_bytes` covers the source index. `log_bytes`, `occurrences`, `groups` and `errors` cover log diagnostics. Use status totals for failed commands across all families. These counters do not describe operating-system disk traffic.
- Repeated requests count equal argument signatures after excluding presentation and measurement flags. Repeated checks restrict this to index, validation, voice check, diagnose and verify. Changed input files can still produce a repeated request. Command filtering precedes the last-N limit. `--compare-previous` subtracts the preceding equally sized window from the current one. Negative time or size indicates a reduction. Compare equivalent work. The full report includes per-command summaries and individual events.
- `game_runs` counts launched game processes. `game_ms` is measured process time excluding pack preparation and file staging. `godot_samples` sums sampled poses across runtime clips, including repeat jobs. Prior records without these fields contribute zero. Use `--task` to group launches. The stored events exclude asset paths, driver fields, expectation text and traces.
- `blender_runs` counts background launches, including nested GLB checks. `rendered_views` counts newly rendered images. `cached_work_ms` sums prior worker execution times for reused Blender scene jobs. This provides a reference for work avoided. It excludes process startup, hashing, export checks and cache reads. Use a wall clock for end-to-end comparisons.
- With a local tokenizer, ModKit automatically counts serialized stdout with the o200k_base encoding. Set `MODKIT_TOKEN_MODE=bytes` to keep lightweight counters only. `--measure-tokens` explicitly requests the tokenizer even in that mode. With the default auto mode, a missing dependency leaves token measurements empty and byte counts intact. Tokenization time is reported separately. Token totals include measured rows only. Cross-window token differences require full coverage. `codex_tokens` stays null. No prompt, reasoning, account or billing telemetry is available.

Optional tokenizer setup in the checkout with Node and npm installed follows. Use only a trusted local module. The configured development environment already has this dependency.

```powershell
npm install --prefix .runtime/bench --ignore-scripts --no-fund --no-audit js-tiktoken@1.0.21
$env:MODKIT_TOKENIZER_MODULE = (Resolve-Path .runtime/bench/node_modules/js-tiktoken).Path
modkit context table.glb --measure-tokens --root $root
modkit metrics --root $root --last 1
```

Without the variable the CLI checks the active Python environment's bench/node_modules/js-tiktoken folder. No network request is needed to count tokens. Keep workspaces private. Diagnostic masking is best effort. Source slices, paths, notes and logs can contain sensitive information. Never package the workspace, detailed reports or generated index. Use one writer per workspace at a time.

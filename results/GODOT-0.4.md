# ModKit 0.4 • Godot runtime evidence

## Test scope

The paired timing tests used Windows retail Defilade 0.1.256, Godot 4.7.1-stable (defilade_mt7z), DefiladeSE 1.1.3 and the Israeli Faction Mod 0.20.1. During development the installed game updated to 0.1.261 with Godot 4.7.1-stable (defilade_mt8a). The full mod review reported below used the newer build. The launcher detected the pack change and refreshed its private 6,415,105,452-byte copy. The two builds were never mixed in one timed comparison. The workspace points to a separate read-only release tree. Every tested process used a disposable application folder, redirected user-data paths and the actual game and SDK. The first 6,383,219,324-byte private pack copy was already present for the timed trials. The mod, game and local adapters are excluded from this bundle.

## How to reproduce the comparison

Use an external indexed release containing three animated GLBs, a configured full game and a [local tokenizer](../docs/INTELLIGENCE.md). Run from the checkout. The paths in the example are placeholders for comparable local models. The command replaces the two detailed report files in the chosen workspace. Use a dedicated test workspace.

```powershell
modkit godot doctor --root $root --report
python -B tests/benchmark_godot.py --root $root --trials 2 '@/mods/sample/models/a.glb' '@/mods/sample/models/b.glb' '@/mods/sample/models/c.glb'
```

[Benchmark implementation](../tests/benchmark_godot.py) · [Trial data](godot-0.4.json) · [Full review counts](retail-review-0.4.json) · [Runtime guide](../docs/GODOT.md)

Three individual validation calls were compared with one batch using the same model order, default checks, detailed local reports and token counting. The first trial ran individual commands first. The second started with the batch. Each method loads the three models through DefiladeSE without executing the faction mod. The separate 18-job review below also loads the mod. Every process starts afresh. No cached check result is returned.

The wall clock covers Python startup, file checks, staging, game startup, sampling, shutdown, report writing, local tokenization and cleanup. Measurements exclude reading the metrics summary and hashing the whole source directory before and after each experiment. Per-model reports must match exactly after dropping the job number and model processing time. Physics helper nodes have stable sibling names in the report. Warnings count toward the output. Counts cover UTF-8 CLI responses including the final newline, encoded offline using o200k_base. They do not measure prompt or reasoning tokens, account usage, network latency or billing.

## Measured savings

The three vehicle assets were Merkava, Eitan and Namer Open. Each method evaluated 27 poses in each trial. The normalized model and animation reports matched across both methods and both orders.

| Workload | Separate game launches | One batch |
|---|---:|---:|
| Trial 1, seconds | 99.55 | 36.49 |
| Trial 2, seconds | 102.69 | 37.48 |
| Median elapsed seconds | 101.12 | 36.98 |
| Median game process seconds | 98.66 | 35.47 |
| Median response bytes | 2,696 | 812 |
| Median response tokens | 834 | 246 |

Batching saved **64.14 seconds (63.43%)** and **588 output tokens (70.50%)** per three-model review on this machine. It avoided two game startups and two repeated copies of command metadata and host diagnostics. Both methods emitted the same shutdown notice per launch. With fewer warnings, a different path length or a different number of jobs, the token comparison will change. Two trials provide a local estimate. This comparison measures 0.4 individual commands against 0.4 batching. Version 0.3 lacked equivalent game execution. No measured claim is made about manual testing or total development time.

## Failure analysis

An initial headless single-model attempt returned pose data, followed by null texture errors and an abnormal exit. The final workflow uses a real renderer, including for minimized windows. A control launch without any test models reported 1,446 resources still in use at process exit. This same Godot shutdown diagnostic appeared during the timed trials. The CLI reports this specific diagnostic as a warning. A nonzero process exit, runtime error, failed motion expectation or incomplete evidence prevents a successful result. The cause of the resources retained at shutdown remains unresolved.

The first detailed report comparison identified a process-global counter in automatic physics helper names. The bridge now records these internal simulator nodes by their sibling index. The timed trials used this normalization. Failed development runs are separate from the repeated trials. Local metrics preserve failed attempts.

## Full mod and visual controls

The private review includes all 12 GLBs in the release. Six models have embedded animation clips. A second job per animated model exercises its own movement driver. Four signed and wrapped travel checks per driver give 24 distance checks plus independent yaw on six pivots. These repeated jobs make 18 checks, 12 clip evaluations and 108 pose samples. Duplicate jobs count twice in the CLI triangle total.

A trusted local adapter ran 11 additional checks with the mod's actual D9 and Machbet scripts. The D9 tests covered binding, blade and actuator motion, phase wrapping and belt instances. The Machbet checks used controlled visual input for rotor, pitch, coast and locator relationships. They do not prove combat effects or projectile alignment during a match.

The faction's self-test flag is read only in headless mode. Passing that flag to a normal renderer run left ten missing messages, which the CLI correctly rejected. The dedicated headless run returned all ten messages but failed engine diagnostics for null textures and leaked dummy texture handles. Those errors remain failures. The mod's built-in checks cover eight infantry variants, one combined Factory and Research marker and one summary marker. The summary text still refers to 0.19 in the mod. Its manifest identifies version 0.20.1. The final review therefore invoked the same test hook on the already loaded mod entry from a private GDScript adapter with the real renderer enabled. The adapter checked that the hook existed in addition to the 11 vehicle checks. All ten required messages were present, all 18 jobs passed their asset checks, and the only remaining issue was the exit census of 1,446 resources. The runtime adapter and the mod's scripts remain outside the toolkit archive.

On 0.1.256 a separate three-second preview of Merkava at phase 0.25 rendered a 768 × 768 image and recorded 179 playback frames. The model contained 64,752 triangles and 201 bones. The interactive run reported 2,041 resources in the shutdown census. The camera and lights belong to a separate world in the running game. Keyboard interaction, multiplayer, live firing and the battlefield rendering pipeline were not independently tested.

On the same build a synthetic three-job control ran two valid jobs and one deliberately inconsistent profile. The latter returned exit 1 and the expected missing-node, unexpected-motion and stationary-object findings. The good profiles had no asset faults. [Automated tests](unittest-0.4.txt) cover separate command and component checks.

## Context and source integrity

The final 0.1.261 review took 44.427 seconds with the private pack already refreshed. The combined response used 248 tokens. The full local JSON report used 106,828 tokens with the same encoding. This difference describes the volume available for selective reading. A developer would rarely need the whole report. The timing comparison above uses only the compact outputs from both methods.

Before and after the paired trials and the final full review, the measurement script compared relative paths, file sizes, modification times and SHA-256 digests of the external release. All 104 files totaling 545,881,227 bytes were unchanged. The separate private cache, measurements and screenshots reside in the toolkit workspace. No game files or proprietary assets are part of the portable archive.

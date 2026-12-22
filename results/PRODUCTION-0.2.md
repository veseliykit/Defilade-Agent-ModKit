# Defilade Agent ModKit 0.2.0 production measurements

## Decision

Use the external index for repeated reviews of the same release. The first pass has an indexing cost. The default repeat check of all 12 GLBs took 818 ms against 2,572 ms for 12 individual 0.1 validations. This saved 68.18% of the measured command time. The combined response used 419 tokens against 1,465 across the individual responses. The reduction in returned text was 71.40%.

The 0.1 release already provided incremental project validation for configured staging trees. The production release had no modkit.json. These results apply to the unconfigured, read-only case. They cannot establish an advantage over a configured 0.1 project cache.

[Raw times, counts and volumes](production-0.2.json) · [Test run](unittest-0.2.txt) · [Benchmark implementation](../tests/benchmark_intel.py)

## Scope and safeguards

- The input was the full Israeli Faction Mod 0.20.1 development release folder on Windows. The harness compared the complete set of 104 relative filenames, byte sizes, modification times and SHA-256 values before and after the benchmark. All matched, including archives and files outside the index. Total size was 545,881,227 bytes. Both external log files also matched.
- No mod initialization, packaging, gameplay, model conversion, animation playback or game process was involved. The previous wheel ran from a temporary trusted checkout. Indexes and counters used a separate empty directory. The report contains no source text, model data or raw logs.
- The scanner indexed 101 supported files, including 16 .gd files and 12 GLBs, reading 288,054,373 bytes for initial hashes. It found 285 function definitions, two classes and 43 file edges across supported inputs. These are static candidates. No claim is made about exact runtime reachability.
- Python 3.13.13 and Khronos glTF Validator 2.0.0-dev.3.10 were used. The suite passed 48 tests, including synthetic parser, caching, deletion, stale definition, cycle, error attribution, privacy, measurement and read-only checks. See the [earlier synthetic results](RESULTS.md) for the original pipeline.

## Time

The benchmark timed fresh child processes, including Python startup, with a monotonic wall clock. It ran five paired trials. Batch order alternated between versions. Each 0.2 trial ran a full pass followed by content-checked and metadata-trusting repeat passes. The OS file cache was not flushed. The data did not change between passes. These are local process times. They exclude human review, model inference, shell orchestration outside the processes and any game session.

| Workload | Processes per batch | Median ms | Comparison |
|---|---:|---:|---|
| 0.1 individual asset validation | 12 | 2,571.822 | Reference for this unconfigured release |
| 0.2 first index plus checks | 1 | 3,378.252 | One initial observation |
| 0.2 forced index rebuild plus checks | 1 | 3,374.341 | 31.20% more time than individual 0.1 checks |
| 0.2 repeated checks with GLB hashes | 1 | 818.475 | 68.18% less than 0.1 and 75.74% less than a forced 0.2 refresh |
| 0.2 repeated checks with --trust-stat | 1 | 168.351 | 95.01% less than a forced 0.2 refresh, with weaker change detection |
| Index only, forced | 1 | 1,691.862 | Full scan and hash |
| Index only, unchanged | 1 | 118.850 | 92.98% less than a forced index refresh |
| Read one complete script | 1 | 40.838 | Direct Python read |
| Request and verify one definition | 1 | 111.121 | 70.283 ms more than the direct read |
| Read two complete logs | 1 | 40.500 | Direct Python read |
| Group and compare the logs | 1 | 146.472 | 105.972 ms more than the direct read |

A five-review illustration includes the startup cost. The sum of the five 0.1 batches was 12.939 s. Combining the observed first index with the first four content-checked repeats gives 6.665 s, a difference of 6.275 s or 48.49%. This is a calculation from measured runs, not a separate continuous user session. The initial investment was recovered on the second review under these conditions.

Every batch matched the individual 0.1 results on per-file status, asset metrics and issue content after normalizing paths. Eight models passed without warnings. Four had two NODE_SKINNED_MESH_NON_ROOT warnings each. No validator errors were found. The repeat passes preserved the findings and avoided 12 model validations each. This result covers generic structural checks. It is not evidence of in-engine behavior or correct articulation.

## Returned context

The harness counted exact captured output, including the JSON envelope where present, using js-tiktoken 1.0.21 and o200k_base offline. Tokenization ran outside timed commands. Byte sizes include line endings. These are tokenizer counts for a chosen representation of returned text. Codex billing, hidden context, reasoning, prompt caching and credit savings were not measured.

| Task | Reference bytes → CLI bytes | Reference tokens → CLI tokens | Reduction |
|---|---:|---:|---:|
| 12 individual validation responses → one combined cached result | 4,618 → 1,347 | 1,465 → 419 | 71.40% |
| Complete Machbet script → requested animate definition | 10,293 → 880 | 3,219 → 308 | 90.43% |
| Two complete Godot logs → compared diagnostic groups | 47,099 → 948 | 17,235 → 244 | 98.58% |

The aggregate validation response retains warnings and totals. Individual model statistics remain local in the index. The requested definition matched lines 234 through 250 inclusive after newline normalization. The current log had five warnings in two groups. Four were repetitions of a new warning. One group was also present in the earlier log. Neither selected frame was indexed in the mod, so the report made no mod source attribution. Synthetic Godot and Blender traces exercised indexed attribution.

These context reductions depend on what the agent would otherwise request. A known exact line slice alone cost 205 tokens. Warning headers alone cost 108 tokens. Those narrower manual selections were cheaper if the locations were already known or comparison and attribution were unnecessary. There is no single productivity or token saving percentage for an entire development session.

## Counter verification

The benchmark enabled local metrics for 36 calls to version 0.2. It observed 72 processed model checks, 120 cached results, 24 repeated checks, 33,634 stdout bytes and zero invalid counter rows. This mixed workload deliberately includes forced work and multiple cache modes. The harness checked event counts and response volume. The CLI timer excludes interpreter startup. The independent wall clock above includes it. The optional per-invocation token counter was tested separately to keep its startup time out of the comparison.

## Reproduction on a private checkout

Use a trusted 0.1.0 wheel and an unconfigured release. Provide absolute input paths and the two exact local log snapshots. This development harness expects successful validation with Khronos available, a known function of up to 40 lines and logs without errors. It requires the development tokenizer under .runtime/bench/node_modules. The release archive does not ship private inputs or the earlier wheel.

```powershell
npm install --prefix .runtime/bench --ignore-scripts --no-fund --no-audit js-tiktoken@1.0.21
python -B tests/benchmark_intel.py --source $release --log $current --baseline $previous --script mods/israel/machbet.gd --symbol animate --start 234 --end 250 --old-wheel $wheel01 --trials 5
```

The benchmark replaces the local results/production-0.2.json after its checks succeed. The exact figures depend on hardware, paths in the old responses, source revisions, file cache and log content. Raw material stays private.

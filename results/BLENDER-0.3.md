# Blender measurements for ModKit 0.3.0

## Scope

All 12 GLB files in the Israeli Faction Mod 0.20.1 development release were opened with Blender 5.3.1 on Windows. The source contained 104 files. Before and after the benchmark, the full set of relative paths, file sizes, modification times and SHA-256 values matched. The toolkit used an isolated workspace. No game installation, game launch, mod deployment or edit to release files was required.

[Raw trials and counters](blender-0.3.json) · [Benchmark](../tests/benchmark_blender.py) · [59 passing tests](unittest-0.3.txt)

## Inspection throughput

Each trial inspected all 12 assets individually, ran the same work in one fresh batch and repeated the batch using validated cached results. The order of the first two modes alternated. Individual runs and uncached batches used --fresh. The comparison uses the same 0.3 implementation on both sides. Version 0.2 did not offer this Blender inspection command.

| Twelve-model workload | Commands | Blender launches | Median wall time | Median stdout tokens | Time reduction vs individual |
|---|---:|---:|---:|---:|---:|
| Individual fresh jobs | 12 | 12 | 13.948 s | 2,534 | Reference |
| One fresh queue | 1 | 1 | 4.545 s | 267 | 67.41% |
| Repeated queue | 1 | 0 | 0.985 s | 268 | 92.94% |

The fresh queue saved 9.403 seconds and reduced the returned token count by 89.46% relative to the 12 separate responses. The queue response summarizes results. Per-model details remain available in a local report. The main advantage of the second queue is time. A cached response is almost as long as a fresh queue response.

The benchmark verified 474,728 triangles across the models against the GLB reader. It also checked object counts, mesh counts, the compact mesh name lists, dimensions, animation intervals, triangle counts and Blender versions for equality between modes. Blender's optional bone display shapes were disabled at import to prevent helper geometry from contaminating mesh totals. These checks cover measured properties. They do not prove in-game behavior or frame-by-frame visual equivalence.

The wall clock covers child processes including Python and Blender startup, input checks, output handling, metrics and token counting. Three trials were run on the same host without flushing system caches. Local o200k_base tokenization contributed a median of 3.207 seconds to the individual commands and 0.267 seconds to the fresh batch. Both modes had measurements enabled. Local token counts describe only the CLI stdout captured during the test. They do not establish Codex billing or total session usage.

## Review workflow

In a separate private workspace, the CLI rendered four views of a vehicle, reduced the mesh of a second vehicle's blade on an isolated copy, exported GLB and blend files, then compared the original blade and exported candidate in two views. The candidate passed the configured structural checks. Geometry fell from 14,028 to 13,434 triangles across that asset. The maximum measured changed pixel fraction was 0.0120363. The difference sheet highlighted changes along the blade edge and fasteners. The candidate remains a review example.

The first three calls launched Blender three times and rendered eight views. Repeating the same commands reused three verified results without launching Blender or rendering again. The local metrics reported 7,092.330 ms of command work followed by 450.055 ms of work, plus 808.003 and 812.858 ms respectively for tokenization. These internal command timers exclude interpreter startup. The paired output sizes were 791 and 796 tokens. This single repeat illustrates time savings on unchanged inputs. It does not measure typical editing speed when a developer changes assets between calls.

## Reproduction

Use a private source folder containing up to 64 self-contained GLBs. Configure Blender and the optional tokenizer as described in the [Blender guide](../docs/BLENDER.md) and [measurement guide](../docs/INTELLIGENCE.md). Run from the source checkout.

```powershell
python -B tests/benchmark_blender.py --source $release --trials 3
python -B -m unittest discover -s tests -v
```

The benchmark writes aggregate data to results/blender-0.3.json and uses a disposable private directory. It does not copy source data into the archive. The private images, edited models, per-task histories and diagnostic reports are excluded from the portable build. For the historical 0.2 benchmark use the matching 0.2 checkout.

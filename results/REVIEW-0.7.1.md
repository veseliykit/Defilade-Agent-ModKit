# Review performance in 0.7.1

The question was how much context and time are spent repeating successful checks. Four standalone processes were compared to one `review run` that executes the same four operations and automatically writes a detailed local report. Two distinct cases were measured. No geometry or gameplay settings were changed.

| Scenario | Measure | Four calls | One review | Reduction |
| --- | --- | ---: | ---: | ---: |
| Public examples | Response tokens | 454 | 74 | 83.7% |
| Public examples | Wall time with local token counting | 1,663.41 ms | 538.62 ms | 67.6% |
| Public examples | Wall time with measurement disabled | 588.32 ms | 271.63 ms | 53.8% |
| Private release | Response tokens | 619 | 78 | 87.4% |
| Private release | Wall time with local token counting | 1,747.64 ms | 618.98 ms | 64.6% |
| Private release | Wall time with measurement disabled | 667.22 ms | 353.65 ms | 47.0% |

## Evidence

- [Public fixture samples](review-0.7.1.json) cover generic GLB validation and geometry audits of two files in [the bundled list](../examples/review.json). The articulated model passes structural validation. This test does not run its motion profile.
- [Private test samples](review-retail-0.7.1.json) cover four read-only geometry inventories of D9, Eitan, Machbet and Merkava in an external Israel 0.20.1 release. Each uses `optimize audit` with a distinct indexed GLB. No mesh processing or export was requested. The 104 paths, modification times and SHA-256 digests agreed before and after the benchmark. The package excludes the author's assets, source tree and raw reports.
- [Unit test run](unittest-0.7.1.txt) covers 109 tests, including malformed manifests, dry runs, duplicate reuse, isolated failures, incomplete checks, result recall and issue truncation.

## Method and limits

The [harness](../tests/benchmark_review.py) warms each path, alternates the order over four pairs per measurement mode, and reports medians on the same Windows host. Timings include process startup, local reporting, token counting where enabled and parsing the JSON response. Comparing the saved report to standalone results happens outside the timer. Every pair had identical per-check metrics and issues. All four commands were distinct. The batch received no duplicate-work credit.

The token metric counts the UTF-8 CLI responses including newlines with o200k_base. It excludes prompts, tool metadata, reasoning, any later detail queries and the initial cost of authoring the list. Absolute counts may vary with the report path. This measures a successful recurring check. It cannot establish billing savings, whole-session speedups, game performance or savings on a failing workload. Part of the time saving comes from invoking the optional tokenizer only once. The measurement-disabled rows separate out that effect.

## Reproduce

From the checkout with Python, Node and local js-tiktoken configured as for `modkit metrics`, run

```powershell
python -B tests/benchmark_review.py --root examples --file review.json --pairs 4
```

For a private test, supply your own writable review workspace and list. Keep the external release separate from that workspace. The script requires a stable, passing set of results and writes local metrics and the latest review. It rejects a mismatch instead of averaging different work.

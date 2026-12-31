# Five tasks with and without Defilade Agent ModKit 0.9.4

All 60 invocations matched the expected answers and exit codes. Each cell lists **standalone Python / ModKit**. These measurements cover the bundled fixtures on Windows using Python 3.13.13.

| Task | First use, tokens | Reuse, tokens | Median time, ms |
|---|---:|---:|---:|
| GLB geometry counts | 200 / 72 | 38 / 72 | 56.32 / 166.25 |
| Ten copies of a mesh assembly | 163 / 134 | 27 / 134 | 54.52 / 163.19 |
| Two WAV recordings | 113 / 71 | 22 / 71 | 62.9 / 172.03 |
| Missing package file | 95 / 168 | 22 / 168 | 54.3 / 173.34 |
| Truncated GLB header | 141 / 107 | 26 / 107 | 55.23 / 230.44 |
| **Total** | **712 / 552** | **135 / 552** | — |

The CLI used 160 fewer visible tokens across five first uses (22.5%). Reusing the scripts saved 417 tokens relative to the CLI. The scripts ran faster in every case. The missing-file check explains one trade-off. The standalone script identifies the first missing file. ModKit also shows broken references from the script and inventory, increasing output length.

## Method

Each task ran in six pairs with alternating order. Each invocation started a fresh Python process on a new private copy with cold project caches. Time includes interpreter startup and captured output. Setup, copying, coding time and tokenization are excluded. Both paths use the same interpreter. The scripts implement only the requested checks on the fixture formats. The CLI runs broader diagnostics. The harness checks the requested fields and exit status, including expected failures. For a truncated GLB, it accepts the brief display suffix `...` after the complete relative path. The original output is counted unchanged.

Visible tokens include the command and stripped stdout, plus each newly written standalone script on first use. Both workflows assume installation is complete. Reuse means a saved script or an installed CLI. Each task is independent. A shared parser could reduce script costs. The harness, requests, debugging and internal model usage are excluded. This comparison cannot predict project-wide cost, development time, game FPS or engineering quality.

## Reproduce

Run `python -B tests/compare_tasks.py` from the checkout using Python 3.10+, Node.js and the optional js-tiktoken package. Set `MODKIT_TOKENIZER_MODULE` to its absolute directory or install it under `bench/node_modules` inside the Python environment. The tokenizer uses o200k_base. No game installation is needed.

[Raw output and timings](comparison.json) · [Harness and baselines](../tests/compare_tasks.py) · [Earlier single-task run](WITHOUT.md)

The original single-task benchmark called its script `inspect_fixture.py`. The suite uses `check.py` throughout, accounting for the one-token difference in the geometry command.

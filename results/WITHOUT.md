# A single GLB inspection with and without ModKit

The task asks for nodes, materials, primitives, vertices and triangles in `examples/static.glb`. Both paths read a private copy of the same bytes. The baseline uses a short Python script for indexed triangle primitives. ModKit uses its general asset inspector with brief output and local measurement disabled. Both paths use the same Python executable with bytecode writes disabled.

[Raw measurements](with-without.json) · [Benchmark source](../tests/compare_toolkit.py)

## Reproduction

Use a source checkout, Python 3.10+, Node.js and the optional js-tiktoken package. Set `MODKIT_TOKENIZER_MODULE` to the absolute directory containing the installed package. The benchmark can also use its location under the active Python environment at `bench/node_modules/js-tiktoken`.

```powershell
python -B tests/compare_toolkit.py
```

The runner uses six pairs of fresh processes, alternating order. It checks equality of the five counts across all twelve responses. Times include process startup and reading stdout. Median time excludes coding, setup, tokenization and installation. This is a local Windows measurement using Python 3.13.13.

| Workflow | First task | Repeat | Median |
| --- | ---: | ---: | ---: |
| Standalone script | 201 | 39 | 74.39 ms |
| ModKit | 72 | 72 | 216.93 ms |

The first task counts newly written code, a command line and stripped stdout together with o200k_base. A repeat reuses the script and counts just the command and stdout. The shared request, fixture and benchmark harness are excluded. Both workflows assume their environment is installed. There is no model call or billing measurement. The difference depends on baseline verbosity, familiarity and reuse. For this single task an existing custom script has the advantage on repeat calls. A broader test would need independent projects and workloads.

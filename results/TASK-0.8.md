# End-to-end development trial for 0.8.0

A fixed development task used 3,370 visible tokens with 0.7.1 and 1,572 with 0.8.0. The reduction was **1,798 tokens (53.4%)**. Total process time increased from 55.44 s to 56.24 s in this pair. There is no measured end-to-end speedup. A separate controlled trial found a 54.7% time reduction when checking the same unchanged animation.

[Per-step results and event counts](task-0.8.json) · [Animation samples](motion-cache-0.8.json) · [123 unit tests](unittest-0.8.0.txt)

## Task and comparison

The work was a muzzle marker migration on a private copy of an existing DefiladeSE mod. The two runs started with byte-equivalent inputs, fresh workspace state, a declared project contract, a five-item review and the same Godot probe. The previous tool came from the archived 0.7.1 wheel. The candidate ran from the 0.8.0 checkout. Both used the same local game, SDK, Python, validation tools and tokenizer.

An optional legacy overlay referenced a missing PNG. The original loader returns immediately when that file is absent. Its constant and unused load block were omitted in **both test fixtures** so a literal-path check would not prevent packaging. No released mod file was edited. The test only covers this fixture. It does not certify the unmodified author's distribution.

1. Establish a baseline with incremental project validation and four model audits. Find the consumers of the selected model. The old workflow queried the existing detailed graph with a short script. The new review included `--focus` and returned the affected files, unit and faction.
2. Locate the old marker name in the integration script, model contract and probe. Rename the GLB node from FirePort to FlashTip while preserving its parent, binary buffer and transform.
3. Run a negative control. Both versions detected the missing required node and incorrect parent reference. Update all three consumers and repeat the review. The same four existing skin warnings remained. Three unaffected geometry audits were recovered from cache in each of the two follow-up reviews.
4. Launch a private full-game host for each run. Both passed five assertions covering rotor motion, pod pitch, coast-down, marker parent and world transform. Both reported a resource warning at shutdown. These assertions do not cover a live combat match.
5. Build with full validation and independently verify each 70-file ZIP. The release SHA-256 digests matched. The comparison also rechecked 104 original file paths, modification times and SHA-256 digests against the pre-test snapshot.

## Token accounting

| Visible material | 0.7.1 | 0.8.0 |
| --- | ---: | ---: |
| Task request and working instructions | 103 | 103 |
| Plan, intermediate comment and handoff | 110 | 110 |
| Invocations and graph query | 289 | 171 |
| Source and graph excerpts | 98 | 72 |
| Edit instructions and file mutation code | 257 | 257 |
| Edit feedback | 33 | 33 |
| ModKit output including the failed review | 2,480 | 826 |
| **Complete visible trace** | **3,370** | **1,572** |

The test harness replayed a scripted authoring sequence with actual file edits, command output, game checks and packaging. It did not run two independent language-model sessions. It used the same short task description, instructions, planning messages and handoff in both arms. Every visible event was counted once with the local o200k_base tokenizer. CLI counters reconciled with the tool-output category in both traces.

The measured change includes the effect of opting into `--brief`, grouped warnings, relative paths and integrated impact lookup. A 66.7% drop in tool output alone would overstate the improvement in the whole task. Cache hits primarily avoid computation. No portion of the token savings can be attributed solely to caching from this pair. Initial fixture preparation, setup of reusable contracts, benchmark code, unrelated development of the toolkit, hidden model reasoning, provider-side context replay and API billing are outside the measurement.

## Time and repeatability

| Measured stage | 0.7.1 | 0.8.0 |
| --- | ---: | ---: |
| All three reviews | 5.95 s | 6.49 s |
| Game validation including host preparation | 38.89 s | 39.06 s |
| Build and verification | 10.43 s | 10.56 s |
| Source queries and edits | 0.17 s | 0.14 s |
| **All operations** | **55.44 s** | **56.24 s** |

The timer includes subprocess startup and local CLI token measurement. It excludes human deliberation and the final act of counting the trace. One matched pair, run in version order, cannot resolve small differences in wall time. Fast model inventories can cost less than validating their keys. The full game and archive operations dominate this workload.

The [separate motion experiment](../tests/benchmark_cache.py) warmed a public synthetic model, then alternated the order of four forced and four cached animation checks. Each invocation ran in a separate process with local token counting. Medians were 1,051.00 ms fresh and 476.45 ms cached. The cached group launched Blender zero times, versus four for the forced group. Per-check metrics and findings agreed. To reproduce, run `python -B tests/benchmark_cache.py` from the checkout with Blender, a local glTF validator and js-tiktoken configured.

Raw traces, private harness, game files, mod assets and release archives stay out of the toolkit. Use [the transcript format](../docs/IMPACT.md) on your own workflows to track savings. Keep the validation criteria identical and include failures and follow-up queries.

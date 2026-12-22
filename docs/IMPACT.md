# Change impact and check reuse

ModKit 0.8.0 keeps authoring rules in the project workspace. It uses the existing `modkit.json` contract and accepts existing review lists. No project conversion is required.

## Daily workflow

```powershell
modkit project impact --root examples --file bake.json --brief
modkit review run impact-review.json --root examples --focus table.glb --brief
modkit review plan impact-review.json --root examples
modkit review run impact-review.json --root examples --brief
modkit review show animation --root examples
modkit build --root examples
modkit verify --root examples
```

The example requires Blender and the local validator for complete motion checks. Never infer a new game run from a cached result.

### What changed

`project impact` compares the workspace to the last project validation or build. It checks paths and hashes without advancing that baseline. A failing validation also records its observations. If a generated output has not changed since its inputs changed, its prior source key remains in force so a repeated check cannot silently clear the stale warning. Untracked inputs and changes before the first baseline cannot be reconstructed.

The directional search starts from file additions, modifications, removals, changed source lists, source contents, effective profiles and changed dependency edges. It follows references from producers to consumers using both old and current graphs, including cycles. It maps affected files to the declared units and factions. Membership changes can affect a faction even when the payload bytes are identical. A new workspace or a pre-0.8 index requires an initial full pass. The compact response lists up to five entries in each group. Use `--report` for the full arrays in `details.impact`.

`project impact --file PATH` projects the consumers of one current file, even before editing. Supply a mod-relative payload path, its full workspace path relative to the root, or an authoring source from `generated`. For the same lookup within a review, add `--focus PATH` to a list containing a project check. Look in `metrics.impact` and the project row's `details.focus`. Other checks still run or reuse matching evidence. The graph recognizes simple literal paths in GDScript. Declare constructed paths in `dependencies`. Provide `generated`, `units` and `factions` where relevant. These are author declarations, not a reconstruction of every runtime dependency.

### What will execute

`review plan FILE` checks the current evidence and predicts the next run. It lists at most six scheduled IDs on stdout. Its optional full report has both lists. A project check always visits its graph. Use `project validate --changed-only` in the list for per-model reuse. The simpler `review run FILE --dry-run` only checks list syntax and allowed operations.

`review run FILE` automatically reuses successful GLB asset inspections, validations, animation checks and geometry audits across processes. Distinct flags, input contents, profile files and selected profile data, declared upstream dependencies, generated sources, worker revisions and relevant validation environment information enter the keys. Indexed geometry audits check the external source digest. Inside one run, a project hash can be shared when the same file's identity, size and timestamps still match. No prior-run file stamp alone grants a review hit. Quit or finish editing files before reviewing. Results are snapshots, and no lock is imposed on the authoring application.

- `processed` counts distinct operations executed, `cached` counts persistent review hits, and `reused` includes those hits plus duplicate arguments within the run. The project row's own metrics describe incremental GLB checks separately.
- A per-list snapshot under `.modkit/reviews` holds clean results. Records have a checksum for accidental corruption. Invalid or missing review receipts cause revalidation. The checksum is not authentication. Use a trusted workspace.
- Failed, skipped, inconclusive and warning results never become clean review receipts. The project validator can reuse a previous nonblocking warning for an unchanged GLB and preserves the warning. Dynamic context, compatibility and voice checks still execute. Package creation always revalidates the full payload. No Godot session is cached by review.
- Use `review run FILE --fresh` after environment changes or to force a new pass, including nested project validation. This keeps the source baseline for stale-file detection. The environment stamp covers the local worker code, Python version, executable paths and file metadata for Blender and Node, the validator version and directly configured local validator files. It cannot cover arbitrary add-ons, OS changes or every transitive external dependency.

### Smaller responses and task accounting

Add `--brief` to request a compact JSON response. The default CLI schema is unchanged. The compact form always includes status and exit. It limits known operation summaries, uses relative paths where possible and groups matching warnings within the first four issues. The count and full saved report retain the original findings. See [compact schema](brief.schema.json). The normal output is preferable for consumers that expect all fields.

Use `modkit metrics transcript trace.json --root WORKSPACE` to count an explicit, local task trace. This is separate from ongoing CLI counters. Provide a JSON object with an `events` array of objects, each containing exactly `kind` and `text`. Supported kinds are `request`, `instructions`, `assistant`, `command`, `source`, `patch`, `tool`, `feedback` and `final`. Use a single kind per message or text fragment and include each captured fragment once. A task may include up to 50,000 events in a 16 MiB file. The optional local js-tiktoken dependency is required.

The tokenizer receives text locally over stdin. The command does not read chat histories or contact a service. It returns counts by kind and a total. A report contains individual lengths, without the input text. Keep raw transcripts private and redact sensitive fields before use. Counts measure visible text once per event. They exclude hidden reasoning, repeated context supplied at inference, actual model tokenization, provider prompt caching and pricing. No estimate of a bill is implied.

See the [full-task comparison](../results/TASK-0.8.md).

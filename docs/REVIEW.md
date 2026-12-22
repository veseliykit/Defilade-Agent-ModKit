# Recurring checks with one short response

Use a review when the same checks recur after many edits. A project owner lists the checks once. The agent runs the list, reads one summary and requests individual evidence only where needed. Special rules for a particular game project belong in that project's data and scripts.

## First use

From the checkout on Windows, run the following commands. The example uses original synthetic geometry.

```powershell
.\modkit.cmd review run review.json --root examples --dry-run
.\modkit.cmd review run review.json --root examples --task export-check
.\modkit.cmd review show parts --root examples --task export-check
.\modkit.cmd metrics show --root examples --task export-check
```

A dry run parses the entire list, validates the requested operations and checks path policy. It does not open the assets or predict their pass status. A real run saves the full results under `.modkit/reports/review-run.json`. The summary gives the number of checks, distinct invocations processed, exact duplicates reused and checks with no issues. The first four affected IDs are in `metrics.attention`. Each returned issue includes its check ID in `measurements.check`. The worst issue controls the exit status. Use the full local report to see every affected ID.

`review show KEY` reads one saved result, including its original status. Add `--report` to save a single full result to `.modkit/reports/review-show.json`. Results are historical. The toolkit checks the manifest digest before recall, but changes to input assets require a fresh run. The next completed run in the same root replaces the report. An invalid definition can leave an older report on disk. Check the current exit status and report field. Use separate roots for concurrent writers.

## Review file

[Example](../examples/review.json) with four checks. A smaller project definition might contain

```json
{
  "checks": {
    "delta": ["project", "validate", "--changed-only"],
    "table": ["animation", "validate", "mods/lab_unit/table.glb", "--profile", "rotor"]
  }
}
```

Use 1 to 32 check IDs containing up to 48 ASCII letters, digits, hyphens or underscores, starting with a letter or digit. Each value is an array of argument strings. Put global options on the outer command. There is no shell evaluation. Use relative paths inside a trusted workspace. The following operations are supported.

| Operation | Arguments allowed in a review |
| --- | --- |
| `project inspect`, `project validate` | Optional `--changed-only` on validate |
| `asset inspect`, `asset validate`, `animation inspect`, `animation validate` | GLB and optional `--profile` file or project profile |
| `optimize audit` | GLB or indexed `@/path`, optional `--copies` and `--budget` |
| `voice check` | Voice manifest |
| `engine inspect` | Optional query terms against the local snapshot |
| `compatibility report`, `context changes` | No arguments, requires existing local data |

The external index supports read-only checks on a release with a separate workspace for reports. Indexed file hashes must match. Source files stay outside the workspace. Project validation may update a local cache. No deployment, generation, interactive preview or game launch is available inside this list.

## Cost and scope

Each run records one metrics event when measurement is enabled. Exact repeated argument lists share one execution inside a run. Version 0.8 reuses successful GLB checks across runs. See [impact, planning, cache keys and forced revalidation](IMPACT.md). Checks run sequentially. The largest savings are generally in command startup, token counting and reducing successful responses. Long-running validators still do their work. On failure, additional evidence can cost tokens. Measure your own case with the [comparison procedure](../results/REVIEW-0.7.1.md).

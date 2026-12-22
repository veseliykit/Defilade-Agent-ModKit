# DefiladeSE project profile

The supported adapter is `defiladese`. It targets the community extender's documented manifest rules. The example [project configuration](../examples/modkit.json) and [fixture manifest](../examples/mods/lab_unit/mod.json) are independent inputs. Use only a staging folder you control.

## Project file

Store `modkit.json` in the workspace root. File names use forward slashes and exact case. The adapter rejects unknown top-level fields.

| Field | Meaning |
|---|---|
| adapter | Required string `defiladese`. |
| mod | Required path `mods/<id>` below the workspace. |
| files | Required nonempty list of all allowed payload paths, relative to the mod. Missing and unlisted files block a release. |
| profiles | Map of profile names to [asset rules](PIPELINES.md). A `default` entry covers unassigned GLBs. |
| assets | GLB path relative to the mod → profile name. Every GLB receives at least baseline checks. |
| dependencies | File → list of referenced files within the mod. Declare anything selected at runtime or composed from path fragments. |
| generated | Generated file in the mod → list of source paths relative to the workspace. |
| units | Author ID → list of files required by that unit. |
| factions | Author ID → list of declared unit IDs. |

Initialization writes an inventory of an existing folder. Review this allowlist before release. If the folder does not exist, initialization seeds two paths and leaves actual creation of the mod to the author. Unit and faction groupings come from the author. No game code is executed or inferred to determine gameplay configuration.

A source change with an unchanged generated artifact produces `generated.stale` until the artifact changes or an author confirms an equivalent rebuild and deliberately resets the local index. On the first validation only the existence and hashes of the files can be established. Simultaneously changing a source and output cannot prove how the latter was generated.

## Manifest and dependency rules

The starting reference is the local retail `docs/MODDER_SDK_GUIDE.md`, manifest section, lines 68–85. The adapter enforces a conservative subset and some stricter project conventions.

- Require a lowercase snake-case ID matching the mod folder, a nonblank name and a three-part semantic version. Optional priority must be an integer. Description, short name and author are strings when present.
- An omitted entry defaults to `main.gd`. An explicit empty string denotes a data-only mod. A nonempty entry points to an existing GDScript. Pack paths must resolve to ZIP or PCK files. A nonempty patch path must name a JSON object.
- Resolve declared dependency IDs as sibling directories of this mod in the staging tree. Validate their manifests recursively and detect cycles. Only the selected mod enters the archive. Stage the dependency structure before validation.
- Inspect simple quoted file names in GDScript. Missing direct names and literal paths under models, assets or audio may trigger findings. This is a conservative heuristic. Use explicit edges for computed paths. Comments, host paths and relative script-specific lookups may require review.
- Use only real files and directories. No symlinks, junctions, traversal, absolute paths in metadata, alternate streams, Windows device names, duplicate case variants, hidden entries or selected development sidecars. Keep private directories and credentials out of staging. The allowlist cannot detect secrets embedded in an approved file.

## Packaging and interoperability

The distribution ZIP contains `mods/<id>/...` with normalized entry times, file attributes and sorted paths. Build compares the exact member names and hashes after reading back the archive. The checksum covers the entire ZIP. Reproducibility is measured on the same Python and compression stack. Different implementations can emit different compressed bytes.

`verify` compares the ZIP with the current source and checksum. It does not sign packages, prove publisher identity, check dependency versions, unpack nested packs, verify GDScript semantics or predict runtime behavior. The game, DefiladeSE and end-user managers remain separate. Use the installed SDK documentation and a controlled in-game test for the target version.

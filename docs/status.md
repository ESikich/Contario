# Implementation status

Last verified against the supported ROM checksums in `tools/contario/rom.py`.

## Complete

- Strict identification of the supplied Contra and SMB revisions.
- Byte-identical Contra rebuild using pinned annotated source and local assets.
- Extraction of SMB World 1-1 surface, underground bonus, and enemy streams.
- Extraction of the source SMB CHR and deterministic JSON/raw manifests.
- Regression tests for ROM layout, signatures, terminators, and outputs.
- Pinned, reproducible build tooling and documented generated-data contract.
- Playable source-level prototype with `CONTARIO` stage text and 30 starting
  lives, built separately from the byte-identical baseline.
- Byte-identical, pinned SMB disassembly rebuild with generated RAM/PRG labels.
- Schema-2 metatile maps produced by executing SMB's original area parser:
  World 1-1 is 3,568×208 pixels and the bonus area is 2,576×208 pixels.
- Deterministic local map previews, normalized per-cell coordinates, and
  collision classification matching SMB's metatile threshold tables.
- A 14-screen Contra terrain playtest generated from World 1-1 collision cells,
  now using 67 deduplicated visual supertiles reconstructed from SMB metatile
  graphics, empty fixed/random enemy generation, stable palettes, Contra-range
  collision markers, and a temporary final-screen stage completion trigger.

## Not yet implemented

The normal `make build` ROM remains the unmodified Contra baseline. The terrain
playtest needs Windows/Mesen validation. The surface background CHR is remapped,
but semantic enemies, interactive blocks, pipe transitions, stomping, power-ups,
and flagpole behavior are not implemented.

## Next implementation milestone

Classify schema-2 metatiles into semantic terrain and collision types, resolve
pipe links and interactive objects, then generate Contra screen/supertile data.
Validate the map against SMB in Mesen 2 before writing it into the playtest ROM.

# Generated World 1-1 format

`make extract` writes local-only artifacts under `generated/`. The primary file,
`world_1_1.json`, is deterministic JSON with schema version `1`.

## Top-level fields

- `schema`: manifest schema version.
- `source_sha256`: checksum of the complete supported SMB iNES file.
- `areas`: surface and underground area streams.
- `enemies`: corresponding enemy streams.
- `links`: the intended surface-to-bonus and bonus-to-surface pipe relationship.

Each stream records its guarded iNES offset, byte length, terminator, raw hex,
and parsed records. Area streams also retain their two-byte header. Separate
`.bin` files contain the exact streams, and `smb.chr` contains the source CHR.
All of these outputs are ignored and must not be committed.

## Current record semantics

Area commands are retained as two-byte records with page, X/Y nibbles, command,
new-page flag, and raw bytes. Enemy commands are two bytes except row `$0e`,
whose area-transition commands consume three bytes.

The current `page` values are structural decoder output, not yet a fully rendered
level map. The extractor does not yet expand SMB's terrain macros, scenery/floor
headers, length fields, page-control commands, pipe destinations, or enemy IDs
into named gameplay objects. Consumers must not interpret `command` or
`enemy_or_command` as a complete semantic model.

`make decode-map` now generates `world_1_1.schema2.json` by executing the
original SMB area parser from the verified PRG. It includes authoritative
13-row metatile columns and nonempty cells with explicit pixel coordinates.
Local grayscale PNG previews visualize metatile IDs.

Schema 2 classifies solid terrain using SMB's own four metatile thresholds and
explicit non-solid exceptions. Pipe links are unresolved, semantic terrain
subtypes are not yet named, and enemies remain in schema 1.
Before the engine adapter consumes it, the decoder must add semantic terrain,
collision/interaction types, item contents, enemy identities, start/checkpoint/
goal records, and resolved links while retaining raw source records.

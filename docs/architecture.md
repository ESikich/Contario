# Architecture

## Inputs and cartridge layouts

The build accepts exactly two checksum-verified iNES files:

| Input | Mapper | PRG | CHR | Role |
| --- | ---: | ---: | ---: | --- |
| US Contra | 2 (UxROM) | 128 KiB | 0 | Executable and output-ROM base |
| Super Mario Bros. | 0 (NROM) | 32 KiB | 8 KiB | World 1-1 data and graphics source |

Contra stores compressed graphics in PRG ROM and uploads them to CHR RAM. SMB
uses fixed CHR ROM. Importing an SMB tile therefore requires extraction,
selection, and conversion into Contra's compressed graphics-loading path; copying
the SMB CHR region onto Contra is not a valid cartridge-level translation.

## Data flow

```text
verified SMB ROM ──> stream + CHR extractor ──> generated manifest/raw data
                                                       │
verified Contra ROM ──> pinned annotated rebuild ──────┴──> engine adapter ──> ROM
```

Today the upper extraction path and the byte-identical Contra rebuild are
implemented. The engine adapter is not. It will translate SMB commands into
Contra screen/supertile data, add entities and interaction state, and package
selected graphics through Contra's existing loader.

The annotated Contra repository is pinned by commit and cloned under `.cache/`.
Its build extracts omitted assets from the user's local Contra ROM. This project
must carry only its own adapter code and patches, not a second copy of that source.

## Address terminology

- **iNES file offset** includes the 16-byte iNES header.
- **PRG offset** is relative to the first PRG byte after any header/trainer.
- **CPU address** is a 6502 address after mapper-2 bank selection.
- **SMB page** is a 256-pixel horizontal level-data page.
- **tile** is an 8×8 pattern; **metatile/supertile** is an engine-defined group.

Every offset in code or documentation must identify which coordinate space it
uses. The offsets in `tools/contario/smb.py` are iNES file offsets for the one
supported SMB checksum and are guarded by stream signatures.

## Engine boundary

The intended adapter preserves Contra's input, player states, aiming, weapons,
projectiles, camera, sprite allocation, audio, lives, and stage lifecycle. New
systems are limited to SMB terrain conversion, imported enemies, upward block
interaction, collectible/power-up state, stomping, pipe transitions, and the
flagpole exit. See `status.md` before assuming any of these exist.


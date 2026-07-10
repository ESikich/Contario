# Contario

Research tooling for translating the actual Super Mario Bros. World 1-1 data
into the US Contra NES engine. ROMs and extracted Nintendo assets are local-only.

The project currently verifies and extracts the source data and rebuilds Contra
byte-for-byte. It does not yet produce a playable World 1-1 conversion.

## Requirements

- Python 3.10+
- GNU Make
- Git
- cc65 (`ca65` and `ld65`)
- The supported US Contra ROM at `roms/Contra.nes`
- The supported SMB ROM at `roms/Super Mario Bros.nes`

Run:

```sh
make verify
make extract
make decode-map
make test
make build
make playtest
make package-playtest
make terrain-playtest
make package-terrain
```

`make extract` generates raw World 1-1, bonus-area, and enemy streams plus a
JSON manifest and SMB CHR dump under ignored `generated/`. `make build` pins and
fetches the annotated Contra disassembly, extracts its missing assets from the
local ROM, and proves a byte-identical baseline at `build/contario.nes`.

`make decode-map` rebuilds a pinned SMB disassembly byte-for-byte, executes
SMB's original area parser, and writes authoritative schema-2 metatile maps and
PNG previews under `generated/`.

The current build is the verified engine baseline. Gameplay injection is not
yet enabled.

`make playtest` creates `build/contario-playtest.nes`, an intentionally modified
Contra-engine prototype suitable for an emulator. Its stage-introduction screen
says `CONTARIO`, and each player starts with 30 total lives. It otherwise plays
like Contra; World 1-1 terrain is not in this prototype yet.

For a remote Linux build and local Windows emulator, `make package-playtest`
creates `dist/contario-playtest-windows.zip`. Copy that single file to Windows
with VS Code's Remote Explorer download action or `scp`, then extract and play.

`make package-terrain` creates `dist/contario-terrain-windows.zip`. This is the
first World 1-1-derived gameplay checkpoint: SMB's map and selected background
CHR are converted into 67 visual Contra supertiles across 14 screens. Enemies,
interactive blocks, items, and pipes are intentionally not implemented yet.

## Documentation

- [Architecture](docs/architecture.md) explains ROM layouts, data flow, and the
  boundary between extraction and engine modification.
- [Generated level format](docs/level-format.md) documents the JSON manifest and
  the semantic limitations of the current decoder.
- [Implementation status](docs/status.md) is the source of truth for completed
  and remaining work.
- [Contributor instructions](AGENTS.md) define repository safety and verification
  requirements for humans and coding agents.

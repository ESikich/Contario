# Contario contributor instructions

These instructions apply to the entire repository.

## Objective and current boundary

Contario is a private NES ROM-research project. The target is Super Mario Bros.
World 1-1, including its underground bonus room, running on the US Contra engine.
Contra remains the ROM base and supplies the player, weapons, controls, rendering,
audio, and lifecycle. SMB supplies level/object/enemy data and selected graphics.

The current output is only a byte-identical Contra baseline. Do not describe it
as a playable conversion until an emulator test proves that the translated level
is entered and can be completed. Keep `docs/status.md` honest whenever the
implementation boundary changes.

## Local-only and generated files

- Never commit, print, upload, or download ROM files for the user.
- Never commit extracted CHR, raw level streams, generated ROMs, patches derived
  from unlicensed content, emulator states, or assets reconstructed from a ROM.
- Inputs belong under ignored `roms/`; generated data belongs under ignored
  `generated/`, `build/`, or `dist/`.
- Code, schemas, checksums, offsets, labels, tests, and documentation may be
  committed. Avoid embedding long byte streams copied from either ROM.
- Keep verification fail-closed. A new ROM revision needs an explicit checksum,
  layout review, offset review, and tests; do not weaken verification to accept it.

## Working conventions

- Use the standard library for Python tooling unless a dependency materially
  simplifies ROM or emulator work.
- Treat file offsets as iNES file offsets and label them as such. CPU addresses,
  PRG offsets, CHR offsets, pages, tiles, and pixels must use distinct names.
- Preserve raw source commands in generated manifests even when a semantic
  decoder is added. Unknown commands must fail or remain explicitly `unknown`;
  never guess silently.
- Put reusable tooling in `tools/contario/`, tests in `tests/`, 6502 patches in
  `asm/` only once they exist, and durable research notes in `docs/`.
- The pinned annotated Contra source is an ignored build dependency under
  `.cache/nes-contra-us`; do not vendor it into this repository.
- Prefer small engine patches that rebuild through ca65 and retain debug symbols.
  Avoid direct ROM byte patching when the labeled Contra source can express the
  change safely.

## Required verification

Run the narrowest relevant checks while developing and all of these before handoff:

```sh
make verify
make extract
make decode-map
make test
make build
make playtest
make package-playtest
```

`make build` must continue to prove byte identity. Intentional source patches go
through separate targets such as `make playtest`; retain the baseline target as
an invariant while gameplay work proceeds.

Any gameplay claim also requires emulator evidence. Mesen 2 is authoritative;
FCEUX is the secondary compatibility check. Record what was exercised in
`docs/status.md`, including untested behavior and known failures.

## Documentation

- `README.md`: onboarding and normal commands.
- `docs/architecture.md`: ROM inputs, data flow, address terminology, and design
  boundaries.
- `docs/level-format.md`: generated manifest contract and decoder limitations.
- `docs/status.md`: completed, current, and remaining implementation work.

Update an existing document rather than adding overlapping progress notes.
Generated reports do not belong in `docs/`.

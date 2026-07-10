from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

from .rom import RomError, verify
from .smb import extract

CONTRA_REPO = "https://github.com/vermiceli/nes-contra-us.git"
CONTRA_COMMIT = "687d651c021fd7020f10d05b970ccb62663c94bd"
SMB_REPO = "https://github.com/Xkeeper0/smb1.git"
SMB_COMMIT = "1cc3c92cbbe8cda44903657f3da332688e806a89"
ASM6F_REPO = "https://github.com/freem/asm6f.git"
ASM6F_COMMIT = "fd03633e7bf2612d7485280b291f9089197ae74b"


def run(args: list[str], cwd: Path | None = None) -> None:
    subprocess.run(args, cwd=cwd, check=True)


def setup_contra(cache: Path) -> None:
    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        run(["git", "clone", "--quiet", CONTRA_REPO, str(cache)])
    run(["git", "fetch", "--quiet", "origin", CONTRA_COMMIT], cache)
    run(["git", "checkout", "--quiet", "--detach", CONTRA_COMMIT], cache)


def materialize_contra(cache: Path, destination: Path) -> None:
    """Export pristine pinned sources without mutating the managed Git cache."""
    archive = destination.parent / "contra-source.zip"
    run(["git", "archive", "--format=zip", "-o", str(archive), CONTRA_COMMIT], cache)
    destination.mkdir(parents=True)
    shutil.unpack_archive(archive, destination)


def clone_pinned(url: str, commit: str, path: Path) -> None:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        run(["git", "clone", "--quiet", url, str(path)])
    run(["git", "fetch", "--quiet", "origin", commit], path)
    run(["git", "checkout", "--quiet", "--detach", commit], path)


def setup_smb(smb: Path, cache: Path) -> Path:
    rom = verify("smb", smb)
    source, assembler = cache / "smb1", cache / "asm6f"
    clone_pinned(SMB_REPO, SMB_COMMIT, source)
    clone_pinned(ASM6F_REPO, ASM6F_COMMIT, assembler)
    run(["make"], assembler)
    shutil.copy2(assembler / "asm6f", source / "asm6f")
    (source / "smb1.chr").write_bytes(rom.chr)
    (source / "bin").mkdir(exist_ok=True)
    run(["./asm6f", "smb1.asm", "bin/smb1.nes", "-n", "-c", "-L"], source)
    if (source / "bin/smb1.nes").read_bytes() != rom.data:
        raise RomError("pinned SMB disassembly did not rebuild byte-identically")
    return source / "bin"


def build_baseline(contra: Path, cache: Path, output: Path) -> None:
    rom = verify("contra", contra)
    setup_contra(cache)
    with tempfile.TemporaryDirectory(prefix="contario-baseline-") as temporary:
        source = Path(temporary) / "source"
        materialize_contra(cache, source)
        shutil.copy2(contra, source / "baserom.nes")
        run(["bash", "build.sh"], source)
        built = (source / "contra.nes").read_bytes()
    if built != rom.data:
        raise RomError("annotated Contra baseline build is not byte-identical")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(built)
    print(f"baseline: {output} sha256={hashlib.sha256(built).hexdigest()}")


def replace_once(path: Path, old: str, new: str) -> None:
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise RomError(f"expected one patch location in {path}, found {count}")
    path.write_text(source.replace(old, new))


def replace_region(path: Path, start: str, end: str, replacement: str) -> None:
    source = path.read_text()
    start_at, end_at = source.find(start), source.find(end)
    if start_at < 0 or end_at < 0 or end_at <= start_at:
        raise RomError(f"unable to find patch region in {path}: {start!r} .. {end!r}")
    path.write_text(source[:start_at] + replacement + source[end_at:])


def replace_once_between(path: Path, start: str, end: str, old: str, new: str) -> None:
    source = path.read_text()
    start_at, end_at = source.find(start), source.find(end)
    if start_at < 0 or end_at < 0 or end_at <= start_at:
        raise RomError(f"unable to find bounded patch region in {path}")
    region = source[start_at:end_at]
    if region.count(old) != 1:
        raise RomError(f"expected one bounded patch location in {path}, found {region.count(old)}")
    path.write_text(source[:start_at] + region.replace(old, new) + source[end_at:])


def build_playtest(contra: Path, cache: Path, output: Path) -> None:
    """Build the first visible, playable source-level Contario prototype."""
    base = verify("contra", contra)
    setup_contra(cache)
    with tempfile.TemporaryDirectory(prefix="contario-playtest-") as temporary:
        source = Path(temporary) / "source"
        materialize_contra(cache, source)
        shutil.copy2(contra, source / "baserom.nes")
        replace_once(
            source / "src/bank6.asm",
            "; \"JUNGLE\" text\ntext_jungle:\n    .byte $22,$4b,$00,$4a,$55,$4e,$47,$4c,$45,$fe",
            "; \"CONTARIO\" prototype stage text\ntext_jungle:\n"
            "    .byte $22,$4b,$43,$4f,$4e,$54,$41,$52,$49,$4f,$fe",
        )
        replace_once(
            source / "src/bank7.asm",
            "init_player_lives:\n    lda #$02                  ; start off with #$02 lives",
            "init_player_lives:\n    lda #$1d                  ; Contario playtest: start with 30 total lives",
        )
        run(["bash", "build.sh"], source)
        built = (source / "contra.nes").read_bytes()
    if built == base.data:
        raise RomError("playtest unexpectedly matches the unmodified Contra ROM")
    if len(built) != len(base.data):
        raise RomError(f"playtest ROM size changed: expected {len(base.data)}, got {len(built)}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(built)
    print(f"playtest: {output} sha256={hashlib.sha256(built).hexdigest()}")
    print("manual test: stage screen says CONTARIO; REST count starts at 30")


def package_playtest(rom: Path, output: Path) -> None:
    if not rom.is_file():
        raise RomError(f"playtest ROM not found: {rom}; run make playtest first")
    digest = hashlib.sha256(rom.read_bytes()).hexdigest()
    if "terrain" in rom.name:
        checklist = """3. Start a one-player game; the stage title should say CONTARIO.
4. Traverse the abstract block layout and compare pipes, pits, stairs, flag, and castle positions with SMB World 1-1.
5. Report the first collision error, visual corruption, softlock, or unexpected enemy.

This is an abstract terrain checkpoint. SMB graphics and interactions are not present yet."""
    else:
        checklist = """3. Start a one-player game.
4. Confirm the stage screen says CONTARIO and REST starts at 30.

This prototype otherwise plays like Contra. SMB World 1-1 is not present yet."""
    instructions = f"""Contario Windows playtest
==========================

1. Extract this ZIP to a local Windows folder.
2. Open contario-playtest.nes in Mesen 2, FCEUX, or another NES emulator.
{checklist}

PowerShell checksum verification:
  (Get-FileHash .\\contario-playtest.nes -Algorithm SHA256).Hash.ToLower()

Compare the result with SHA256SUMS.txt.
"""
    output.parent.mkdir(parents=True, exist_ok=True)
    timestamp = (1980, 1, 1, 0, 0, 0)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in (
            ("contario-playtest.nes", rom.read_bytes()),
            ("SHA256SUMS.txt", f"{digest}  contario-playtest.nes\n".encode()),
            ("README-WINDOWS.txt", instructions.encode()),
        ):
            info = zipfile.ZipInfo(name, timestamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    print(f"package: {output} sha256={hashlib.sha256(output.read_bytes()).hexdigest()}")


def build_terrain_playtest(contra: Path, smb: Path, cache: Path, output: Path) -> None:
    from .smb_emulated import decode_area, read_labels
    from .terrain import build_visual_terrain, terrain_assembly

    base, mario = verify("contra", contra), verify("smb", smb)
    labels_dir = setup_smb(smb, cache)
    labels = read_labels(labels_dir)
    columns = decode_area(mario, labels, None)
    terrain = build_visual_terrain(columns, mario, labels)
    screen_block, supertile_block, palette_block = terrain_assembly(terrain)
    setup_contra(cache / "nes-contra-us")

    with tempfile.TemporaryDirectory(prefix="contario-terrain-") as temporary:
        source = Path(temporary) / "source"
        materialize_contra(cache / "nes-contra-us", source)
        shutil.copy2(contra, source / "baserom.nes")
        bank2, bank3 = source / "src/bank2.asm", source / "src/bank3.asm"
        bank6, bank7 = source / "src/bank6.asm", source / "src/bank7.asm"
        replace_region(bank2, "level_1_supertiles_screen_ptr_table:", "; pointer table for level 2", screen_block)
        replace_region(bank3, "level_1_supertile_data:", "; level 1 enemy super-tiles", supertile_block)
        replace_region(bank3, "level_1_nametable_update_supertile_data:", "; palette data - level 1",
                       "level_1_nametable_update_supertile_data:\n    .res $10, $00\n\n")
        replace_region(bank3, "level_1_palette_data:", "; each byte is the palette for an entire super-tile", palette_block)
        replace_once_between(bank2, "level_1_header:", "; header for level 2",
            ".byte $0b                                 ; alternate graphics loading (+2)",
            ".byte $ff                                 ; Contario: disable Jungle alternate graphics")
        replace_once_between(bank2, "level_1_header:", "; header for level 2",
            ".byte $0b                                 ; section to stop scrolling at (+2) (level length)",
            f".byte ${len(terrain.screens)-2:02x}                                 ; Contario final screen")
        replace_once(bank2, "    .byte $90,$00,$d8,$00,$d0,$c8,$c0,$00",
                     "    .byte $00,$00,$d8,$00,$d0,$c8,$c0,$00")
        replace_once_between(bank2, "level_1_header:", "; header for level 2",
            ".byte $05,$08,$05,$08                     ; palette indexes into game_palettes for cycling the 4th nametable palette index",
            ".byte $05,$05,$05,$05                     ; Contario: disable palette cycling")
        # Empty all fixed Jungle enemy screens while retaining a valid pointer per page.
        enemy = ["level_1_enemy_screen_ptr_tbl:"]
        enemy.extend(f"    .addr contario_enemy_screen_{i:02x}" for i in range(len(terrain.screens)))
        for i in range(len(terrain.screens)):
            enemy.extend((f"contario_enemy_screen_{i:02x}:", "    .byte $ff"))
        replace_region(bank2, "level_1_enemy_screen_ptr_tbl:", "; pointer table for level 2 enemy groups", "\n".join(enemy) + "\n\n")
        # At the final scroll point, complete Stage 1 without requiring the Jungle wall boss.
        old = "    sta LEVEL_STOP_SCROLL          ; mark that boss auto scroll has started (LEVEL_STOP_SCROLL = #$ff)\n\n@exit_mark_scroll_enabled:"
        new = "    sta LEVEL_STOP_SCROLL          ; mark that auto scroll has started\n    lda CURRENT_LEVEL\n    bne @exit_mark_scroll_enabled\n    lda #$01\n    sta BOSS_DEFEATED_FLAG          ; Contario terrain goal reached\n\n@exit_mark_scroll_enabled:"
        replace_once(bank7, old, new)
        replace_once(bank6, "; \"JUNGLE\" text\ntext_jungle:\n    .byte $22,$4b,$00,$4a,$55,$4e,$47,$4c,$45,$fe",
                     "; \"CONTARIO\" terrain playtest\ntext_jungle:\n    .byte $22,$4b,$43,$4f,$4e,$54,$41,$52,$49,$4f,$fe")
        run(["bash", "build.sh"], source)  # extract local-only assets once
        if terrain.graphic_data is None:
            raise RomError("visual terrain did not generate CHR data")
        (source / "src/assets/graphic_data/graphic_data_05.bin").write_bytes(terrain.graphic_data)
        for name in ("ram", "constants", "ines_header", "bank0", "bank1", "bank2", "bank3", "bank4", "bank5", "bank6", "bank7"):
            run(["ca65", "-D", "Contra", "--debug-info", "-o", f"obj/{name}.o", f"src/{name}.asm"], source)
        objects = [f"./obj/{name}.o" for name in ("ram", "constants", "ines_header", "bank0", "bank1", "bank2", "bank3", "bank4", "bank5", "bank6", "bank7")]
        run(["ld65", "-C", "contra.cfg", "--dbgfile", "contra.dbg", *objects, "-o", "contra.nes"], source)
        built = (source / "contra.nes").read_bytes()
    if built == base.data or len(built) != len(base.data):
        raise RomError("terrain playtest output invariant failed")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(built)
    print(f"terrain playtest: {len(terrain.screens)} screens, {len(terrain.supertiles)} supertiles")
    print(f"output: {output} sha256={hashlib.sha256(built).hexdigest()}")


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="contario")
    sub = p.add_subparsers(dest="command", required=True)
    v = sub.add_parser("verify")
    v.add_argument("--contra", type=Path, required=True)
    v.add_argument("--smb", type=Path, required=True)
    e = sub.add_parser("extract")
    e.add_argument("--smb", type=Path, required=True)
    e.add_argument("--output", type=Path, required=True)
    s = sub.add_parser("setup-contra")
    s.add_argument("--cache", type=Path, required=True)
    b = sub.add_parser("build-baseline")
    b.add_argument("--contra", type=Path, required=True)
    b.add_argument("--cache", type=Path, required=True)
    b.add_argument("--output", type=Path, required=True)
    ptest = sub.add_parser("build-playtest")
    ptest.add_argument("--contra", type=Path, required=True)
    ptest.add_argument("--cache", type=Path, required=True)
    ptest.add_argument("--output", type=Path, required=True)
    package = sub.add_parser("package-playtest")
    package.add_argument("--rom", type=Path, required=True)
    package.add_argument("--output", type=Path, required=True)
    ss = sub.add_parser("setup-smb")
    ss.add_argument("--smb", type=Path, required=True)
    ss.add_argument("--cache", type=Path, required=True)
    dm = sub.add_parser("decode-map")
    dm.add_argument("--smb", type=Path, required=True)
    dm.add_argument("--cache", type=Path, required=True)
    dm.add_argument("--output", type=Path, required=True)
    tp = sub.add_parser("build-terrain-playtest")
    tp.add_argument("--contra", type=Path, required=True)
    tp.add_argument("--smb", type=Path, required=True)
    tp.add_argument("--cache", type=Path, required=True)
    tp.add_argument("--output", type=Path, required=True)
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "verify":
            for kind in ("contra", "smb"):
                rom = verify(kind, getattr(args, kind))
                print(f"{kind}: OK sha256={rom.hashes()['sha256']} mapper={rom.mapper}")
        elif args.command == "extract":
            manifest = extract(verify("smb", args.smb), args.output)
            print(f"extracted {sum(len(v) for v in (manifest['areas'], manifest['enemies']))} streams")
        elif args.command == "setup-contra":
            setup_contra(args.cache)
        elif args.command == "build-baseline":
            build_baseline(args.contra, args.cache, args.output)
        elif args.command == "build-playtest":
            build_playtest(args.contra, args.cache, args.output)
        elif args.command == "package-playtest":
            package_playtest(args.rom, args.output)
        elif args.command == "setup-smb":
            setup_smb(args.smb, args.cache)
        elif args.command == "decode-map":
            from .smb_emulated import generate_schema2
            rom = verify("smb", args.smb)
            labels = setup_smb(args.smb, args.cache)
            result = generate_schema2(rom, labels, args.output)
            for name, area in result["areas"].items():
                print(f"{name}: {area['width']}x{area['height']} pixels, {len(area['objects'])} nonempty cells")
        elif args.command == "build-terrain-playtest":
            build_terrain_playtest(args.contra, args.smb, args.cache, args.output)
    except (RomError, subprocess.CalledProcessError) as error:
        print(f"error: {error}")
        return 2
    return 0

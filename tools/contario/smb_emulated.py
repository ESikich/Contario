"""Execute SMB's original area parser to obtain authoritative metatile maps.

Approach derived from Matthew Earl's MIT-licensed SMB level extractor:
https://gist.github.com/matthewearl/733bba717780604813ed588d8ea7875f
Copyright (c) 2018 Matthew Earl.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from py65emu.cpu import CPU
from py65emu.mmu import MMU
from PIL import Image

from .rom import INesRom, RomError


SOLID_UPPER_EXT = (0x10, 0x61, 0x88, 0xC4)
NON_SOLID_METATILES = {0x00, 0x26, 0x5F, 0x60, 0xC2, 0xC3}
FLOOR_METATILES = {0x54}


def classify_metatile(value: int) -> tuple[str, str]:
    """Mirror SMB's CheckForSolidMTiles plus explicit non-solid exceptions."""
    if value in (0xC2, 0xC3):
        return "coin", "passable"
    if value in (0x5F, 0x60):
        return "hidden_block", "passable"
    if value in FLOOR_METATILES:
        return "ground", "floor"
    if value in NON_SOLID_METATILES:
        return "background", "passable"
    group = value >> 6
    if value >= SOLID_UPPER_EXT[group]:
        return "terrain", "solid"
    return "background", "passable"


def read_labels(directory: Path) -> dict[str, int]:
    labels: dict[str, int] = {}
    pattern = re.compile(r"^\$([0-9A-Fa-f]{4})#([^#]+)#$")
    for path in directory.glob("*.nl"):
        for line in path.read_text().splitlines():
            match = pattern.match(line)
            if match:
                labels[match.group(2)] = int(match.group(1), 16)
    return labels


def execute(cpu: CPU, address: int) -> None:
    stack = cpu.r.s
    cpu.JSR(address)
    steps = 0
    while cpu.r.s != stack:
        cpu.step()
        steps += 1
        if steps > 2_000_000:
            raise RomError(f"SMB parser did not return from ${address:04x}")


def decode_area(rom: INesRom, labels: dict[str, int], area_pointer: int | None) -> list[list[int]]:
    required = {
        "WorldNumber", "AreaNumber", "AreaPointer", "HalfwayPage",
        "AltEntranceControl", "PrimaryHardMode", "OperMode_Task",
        "LoadAreaPointer", "InitializeArea", "AreaParserCore",
        "IncrementColumnPos", "MetatileBuffer",
    }
    missing = sorted(required - labels.keys())
    if missing:
        raise RomError(f"SMB labels missing: {', '.join(missing)}")
    mmu = MMU([(0x0000, 0x0800, False, []), (0x8000, 0x10000, True, list(rom.prg))])
    cpu = CPU(mmu, 0)
    if area_pointer is None:
        mmu.write(labels["WorldNumber"], 0)
        mmu.write(labels["AreaNumber"], 0)
        execute(cpu, labels["LoadAreaPointer"])
    else:
        mmu.write(labels["AreaPointer"], area_pointer)
    for name in ("HalfwayPage", "AltEntranceControl", "PrimaryHardMode", "OperMode_Task"):
        mmu.write(labels[name], 0)
    execute(cpu, labels["InitializeArea"])
    columns: list[list[int]] = []
    for _ in range(1000):
        execute(cpu, labels["AreaParserCore"])
        columns.append([mmu.read(labels["MetatileBuffer"] + row) for row in range(13)])
        execute(cpu, labels["IncrementColumnPos"])
        if len(columns) >= 96 and columns[-48:] == columns[-96:-48]:
            columns = columns[:-80]
            break
    else:
        raise RomError("SMB area parser did not reach its repeating tail")
    return columns


def write_png(path: Path, columns: list[list[int]]) -> None:
    scale = 4
    width, height = len(columns) * scale, 13 * scale
    pixels = bytearray()
    for row in range(13):
        for _ in range(scale):
            for column in columns:
                pixels.extend(bytes((column[row],)) * scale)
    Image.frombytes("L", (width, height), bytes(pixels)).save(path, optimize=False)


def generate_schema2(rom: INesRom, labels_dir: Path, output: Path) -> dict:
    labels = read_labels(labels_dir)
    areas = {
        "world_1_1": decode_area(rom, labels, None),
        "bonus": decode_area(rom, labels, 0xC2),
    }
    result: dict = {
        "schema": 2,
        "source_sha256": rom.hashes()["sha256"],
        "coordinate_system": {"unit": "pixel", "metatile_pixels": 16, "rows": 13},
        "areas": {},
        "links": [
            {"from": "world_1_1", "to": "bonus", "kind": "pipe", "resolved": False},
            {"from": "bonus", "to": "world_1_1", "kind": "return_pipe", "resolved": False},
        ],
    }
    output.mkdir(parents=True, exist_ok=True)
    for name, columns in areas.items():
        cells = []
        for x, column in enumerate(columns):
            for y, value in enumerate(column):
                if value == 0:
                    continue
                kind, collision = classify_metatile(value)
                cells.append({
                    "id": f"{name}:{x}:{y}", "x": x * 16, "y": y * 16,
                    "width": 16, "height": 16, "metatile": value,
                    "kind": kind, "collision": collision,
                })
        result["areas"][name] = {
            "width": len(columns) * 16,
            "height": 208,
            "columns": columns,
            "objects": cells,
        }
        write_png(output / f"{name}-metatiles.png", columns)
    (output / "world_1_1.schema2.json").write_text(json.dumps(result, indent=2) + "\n")
    return result

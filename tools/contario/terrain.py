from __future__ import annotations

from dataclasses import dataclass

from .rom import INesRom, RomError
from .smb_emulated import classify_metatile


@dataclass(frozen=True)
class ContraTerrain:
    screens: list[list[int]]
    supertiles: list[list[int]]
    palettes: list[int]
    graphic_data: bytes | None = None


def build_contra_terrain(columns: list[list[int]]) -> ContraTerrain:
    """Convert 16px SMB collision cells to Contra's 32px, 8x7 screen grid."""
    screen_count = (len(columns) + 15) // 16
    masks: dict[int, int] = {}
    screens: list[list[int]] = []

    def is_solid(x: int, y: int) -> bool:
        # One empty 16px row above SMB's 13 rows fits Contra's 224px screen.
        source_y = y - 1
        if x < 0 or x >= len(columns) or source_y < 0 or source_y >= 13:
            return False
        return classify_metatile(columns[x][source_y])[1] in ("solid", "floor")

    for page in range(screen_count):
        screen = []
        for sy in range(7):
            for sx in range(8):
                x, y = page * 16 + sx * 2, sy * 2
                mask = 0
                for bit, (dx, dy) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
                    if is_solid(x + dx, y + dy):
                        mask |= 1 << bit
                if mask not in masks:
                    masks[mask] = len(masks)
                screen.append(masks[mask])
        if len(screen) != 56:
            raise RomError("generated Contra screen is not 8x7 supertiles")
        screens.append(screen)

    # $c3 is in Contra's empty collision range and $02 is in its floor range.
    # Both are populated by the normal Stage 1 graphics load.
    supertiles: list[list[int]] = [[0xC3] * 16 for _ in masks]
    for mask, index in masks.items():
        tiles = [0xC3] * 16
        for bit, (qx, qy) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
            if mask & (1 << bit):
                for dy in range(2):
                    for dx in range(2):
                        tiles[(qy * 2 + dy) * 4 + qx * 2 + dx] = 0x02
        supertiles[index] = tiles
    if len(supertiles) > 0x80:
        raise RomError("too many generated Contra supertiles")
    return ContraTerrain(screens, supertiles, [0x00] * len(supertiles))


def build_visual_terrain(columns: list[list[int]], rom: INesRom, labels: dict[str, int]) -> ContraTerrain:
    def read_cpu(address: int) -> int:
        if not 0x8000 <= address <= 0xFFFF:
            raise RomError(f"SMB metatile pointer outside PRG: ${address:04x}")
        return rom.prg[address - 0x8000]

    low, high = labels["MetatileGraphics_Low"], labels["MetatileGraphics_High"]
    compositions: dict[int, tuple[int, int, int, int]] = {}
    patterns: dict[tuple[int, int, int, int], int] = {}
    source_screens: list[list[tuple[int, int, int, int]]] = []
    for page in range((len(columns) + 15) // 16):
        screen = []
        for sy in range(7):
            for sx in range(8):
                values = []
                for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
                    x, y = page * 16 + sx * 2 + dx, sy * 2 + dy - 1
                    values.append(columns[x][y] if x < len(columns) and 0 <= y < 13 else 0)
                key = tuple(values)
                patterns.setdefault(key, len(patterns))
                screen.append(key)
                for value in values:
                    if value not in compositions:
                        group, index = value >> 6, value & 0x3F
                        pointer = read_cpu(low + group) | (read_cpu(high + group) << 8)
                        compositions[value] = tuple(read_cpu(pointer + index * 4 + i) for i in range(4))
        source_screens.append(screen)

    used_tiles = sorted({tile for comp in compositions.values() for tile in comp})
    if len(used_tiles) > 160:
        raise RomError(f"SMB background needs {len(used_tiles)} tiles; Contra window holds 160")
    tile_map = {tile: 0x60 + i for i, tile in enumerate(used_tiles)}
    supertiles = [[0] * 16 for _ in patterns]
    palettes = [0] * len(patterns)
    for key, out_index in patterns.items():
        palette = 0
        for quadrant, value in enumerate(key):
            qx, qy = ((0, 0), (1, 0), (0, 1), (1, 1))[quadrant]
            palette |= (value >> 6) << (quadrant * 2)
            comp = compositions[value]  # SMB order: TL, BL, TR, BR
            arranged = (comp[0], comp[2], comp[1], comp[3])
            for i, tile in enumerate(arranged):
                dx, dy = i & 1, i >> 1
                destination = tile_map[tile]
                if i == 0:
                    collision = classify_metatile(value)[1]
                    if collision == "floor":
                        destination = 0x01
                    elif collision == "solid":
                        destination = 0xFF
                supertiles[out_index][(qy * 2 + dy) * 4 + qx * 2 + dx] = destination
        palettes[out_index] = palette
    screens = [[patterns[key] for key in screen] for screen in source_screens]

    chr_bytes = b"".join(rom.chr[0x1000 + tile * 16:0x1010 + tile * 16] for tile in used_tiles)
    # Collision is encoded in Contra's pattern index. Reserve tile $01 for a
    # floor sample and $ff for a fully solid sample, then load visual-only tiles.
    floor_tile = compositions[0x54][0]
    solid_tile = compositions[0xC0][0]
    encoded = bytearray((0x10, 0x10, 0x90))
    encoded.extend(rom.chr[0x1000 + floor_tile * 16:0x1010 + floor_tile * 16])
    encoded.extend((0x7F, 0xF0, 0x1F, 0x90))
    encoded.extend(rom.chr[0x1000 + solid_tile * 16:0x1010 + solid_tile * 16])
    encoded.extend((0x7F, 0x00, 0x16))
    for start in range(0, len(chr_bytes), 0x7E):
        chunk = chr_bytes[start:start + 0x7E]
        encoded.append(0x80 | len(chunk))
        encoded.extend(chunk)
    encoded.append(0xFF)
    return ContraTerrain(screens, supertiles, palettes, bytes(encoded))


def terrain_assembly(terrain: ContraTerrain) -> tuple[str, str, str]:
    pointers = ["level_1_supertiles_screen_ptr_table:"]
    pointers.extend(f"    .addr contario_screen_{i:02x}" for i in range(len(terrain.screens)))
    screen_data = []
    for i, screen in enumerate(terrain.screens):
        screen_data.append(f"contario_screen_{i:02x}:")
        for start in range(0, 56, 8):
            screen_data.append("    .byte " + ",".join(f"${x:02x}" for x in screen[start:start + 8]))
    screen_block = "\n".join(pointers + [""] + screen_data) + "\n\n"

    supertile = ["level_1_supertile_data:"]
    for tiles in terrain.supertiles:
        supertile.append("    .byte " + ",".join(f"${x:02x}" for x in tiles))
    supertile_block = "\n".join(supertile) + "\n\n"
    palette_block = "level_1_palette_data:\n    .byte " + ",".join(f"${x:02x}" for x in terrain.palettes) + "\n\n"
    return screen_block, supertile_block, palette_block

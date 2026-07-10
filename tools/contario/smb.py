from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .rom import INesRom, RomError


@dataclass(frozen=True)
class StreamSpec:
    name: str
    offset: int
    header_size: int
    terminator: int
    signature: bytes


# File offsets in the exact supported SMB iNES image. Signatures make these
# fail closed if a different or modified image is accidentally accepted.
STREAMS = (
    StreamSpec("world_1_1_area", 0x269E, 2, 0xFD, bytes.fromhex("50 21 07 81 47 24")),
    StreamSpec("world_1_1_enemies", 0x1F11, 0, 0xFF, bytes.fromhex("1e c2 00 6b 06 8b")),
    StreamSpec("bonus_area", 0x2D89, 2, 0xFD, bytes.fromhex("48 01 0e 01 00 5a")),
    StreamSpec("bonus_enemies", 0x2143, 0, 0xFF, bytes.fromhex("1e a5 0a 2e 28 27")),
)


def read_stream(rom: INesRom, spec: StreamSpec) -> bytes:
    if rom.data[spec.offset : spec.offset + len(spec.signature)] != spec.signature:
        raise RomError(f"{spec.name} signature mismatch at ${spec.offset:04x}")
    end = rom.data.find(bytes((spec.terminator,)), spec.offset + spec.header_size)
    if end < 0:
        raise RomError(f"unterminated SMB stream: {spec.name}")
    return rom.data[spec.offset : end + 1]


def area_records(raw: bytes, header_size: int) -> list[dict]:
    records = []
    body = raw[header_size:-1]
    if len(body) % 2:
        raise RomError("area stream contains an incomplete two-byte object")
    page = 0
    for index in range(0, len(body), 2):
        a, b = body[index : index + 2]
        # SMB area objects are two-byte commands. Bit 7 of byte two selects a
        # new page for ordinary objects; page-control commands are retained raw.
        if b & 0x80:
            page += 1
        records.append({
            "index": index // 2,
            "page": page,
            "x_nibble": a >> 4,
            "y_nibble": a & 0x0F,
            "command": b & 0x7F,
            "new_page": bool(b & 0x80),
            "raw": f"{a:02x}{b:02x}",
        })
    return records


def enemy_records(raw: bytes) -> list[dict]:
    records, page, i = [], 0, 0
    body = raw[:-1]
    while i < len(body):
        a = body[i]
        if i + 1 >= len(body):
            raise RomError("enemy stream contains a truncated command")
        b = body[i + 1]
        # Row $0e in the first byte is SMB's three-byte pipe/area-transition
        # record. All other enemy records consume two bytes.
        size = 3 if (a & 0x0F) == 0x0E else 2
        chunk = body[i : i + size]
        if len(chunk) != size:
            raise RomError("enemy stream contains a truncated three-byte command")
        if b & 0x80:
            page += 1
        records.append({
            "index": len(records),
            "page": page,
            "x_nibble": a >> 4,
            "y_nibble": a & 0x0F,
            "enemy_or_command": b & 0x3F,
            "hard_mode": bool(b & 0x40),
            "new_page": bool(b & 0x80),
            "raw": chunk.hex(),
        })
        i += size
    return records


def extract(rom: INesRom, output: str | Path) -> dict:
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    streams = {spec.name: read_stream(rom, spec) for spec in STREAMS}
    manifest = {
        "schema": 1,
        "source_sha256": rom.hashes()["sha256"],
        "areas": {},
        "enemies": {},
        "links": [{"from": "world_1_1_area", "to": "bonus_area", "kind": "pipe"},
                  {"from": "bonus_area", "to": "world_1_1_area", "kind": "return_pipe"}],
    }
    for spec in STREAMS:
        raw = streams[spec.name]
        entry = {
            "rom_offset": spec.offset,
            "length": len(raw),
            "terminator": spec.terminator,
            "raw_hex": raw.hex(),
        }
        if spec.header_size:
            entry["header"] = raw[:spec.header_size].hex()
            entry["records"] = area_records(raw, spec.header_size)
            manifest["areas"][spec.name] = entry
        else:
            entry["records"] = enemy_records(raw)
            manifest["enemies"][spec.name] = entry
        (output / f"{spec.name}.bin").write_bytes(raw)
    (output / "smb.chr").write_bytes(rom.chr)
    (output / "world_1_1.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest

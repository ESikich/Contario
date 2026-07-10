from __future__ import annotations

from dataclasses import dataclass
from hashlib import md5, sha1, sha256
from pathlib import Path


class RomError(ValueError):
    pass


@dataclass(frozen=True)
class INesRom:
    path: Path
    data: bytes
    prg_banks: int
    chr_banks: int
    mapper: int
    trainer: bool

    @property
    def payload_offset(self) -> int:
        return 16 + (512 if self.trainer else 0)

    @property
    def prg(self) -> bytes:
        start = self.payload_offset
        return self.data[start : start + self.prg_banks * 16384]

    @property
    def chr(self) -> bytes:
        start = self.payload_offset + self.prg_banks * 16384
        return self.data[start : start + self.chr_banks * 8192]

    def hashes(self) -> dict[str, str]:
        return {
            "md5": md5(self.data).hexdigest(),
            "sha1": sha1(self.data).hexdigest(),
            "sha256": sha256(self.data).hexdigest(),
        }


def load_ines(path: str | Path) -> INesRom:
    path = Path(path)
    if not path.is_file():
        raise RomError(f"ROM not found: {path}")
    data = path.read_bytes()
    if len(data) < 16 or data[:4] != b"NES\x1a":
        raise RomError(f"not an iNES ROM: {path}")
    prg_banks, chr_banks = data[4], data[5]
    flags6, flags7 = data[6], data[7]
    mapper = (flags6 >> 4) | (flags7 & 0xF0)
    trainer = bool(flags6 & 0x04)
    expected = 16 + (512 if trainer else 0) + prg_banks * 16384 + chr_banks * 8192
    if len(data) != expected:
        raise RomError(f"invalid ROM length for header: {path}: expected {expected}, got {len(data)}")
    return INesRom(path, data, prg_banks, chr_banks, mapper, trainer)


SUPPORTED = {
    "contra": {
        "md5": "7bdad8b4a7a56a634c9649d20bd3011b",
        "sha256": "26541a5550ee22deeb3d5484e4a96130219b58cff74d068fb1eb6567fa5e5519",
        "layout": (8, 0, 2),
    },
    "smb": {
        "md5": "811b027eaf99c2def7b933c5208636de",
        "sha256": "f61548fdf1670cffefcc4f0b7bdcdd9eaba0c226e3b74f8666071496988248de",
        "layout": (2, 1, 0),
    },
}


def verify(kind: str, path: str | Path) -> INesRom:
    rom = load_ines(path)
    spec = SUPPORTED[kind]
    actual_layout = (rom.prg_banks, rom.chr_banks, rom.mapper)
    if actual_layout != spec["layout"]:
        raise RomError(f"unsupported {kind} layout {actual_layout}; expected {spec['layout']}")
    hashes = rom.hashes()
    if hashes["sha256"] != spec["sha256"]:
        raise RomError(
            f"unsupported {kind} revision: sha256={hashes['sha256']} "
            f"(expected {spec['sha256']})"
        )
    return rom


import tempfile
import unittest
from pathlib import Path

from tools.contario.rom import RomError, load_ines, verify
from tools.contario.smb import STREAMS, extract, read_stream
from tools.contario.cli import replace_once


ROOT = Path(__file__).resolve().parents[1]


class RomTests(unittest.TestCase):
    def test_supplied_roms_are_supported(self):
        self.assertEqual(verify("contra", ROOT / "roms/Contra.nes").mapper, 2)
        self.assertEqual(verify("smb", ROOT / "roms/Super Mario Bros.nes").mapper, 0)

    def test_bad_magic_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.nes"
            path.write_bytes(bytes(16))
            with self.assertRaisesRegex(RomError, "not an iNES"):
                load_ines(path)

    def test_world_streams_are_present_and_terminated(self):
        rom = verify("smb", ROOT / "roms/Super Mario Bros.nes")
        for spec in STREAMS:
            raw = read_stream(rom, spec)
            self.assertEqual(raw[-1], spec.terminator)
            self.assertTrue(raw.startswith(spec.signature))

    def test_extraction_manifest_and_chr(self):
        rom = verify("smb", ROOT / "roms/Super Mario Bros.nes")
        with tempfile.TemporaryDirectory() as directory:
            manifest = extract(rom, directory)
            self.assertIn("world_1_1_area", manifest["areas"])
            self.assertIn("bonus_area", manifest["areas"])
            self.assertIn("world_1_1_enemies", manifest["enemies"])
            self.assertEqual((Path(directory) / "smb.chr").stat().st_size, 8192)

    def test_source_patch_requires_one_exact_location(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.asm"
            path.write_text("old\n")
            replace_once(path, "old", "new")
            self.assertEqual(path.read_text(), "new\n")
            with self.assertRaisesRegex(RomError, "expected one patch location"):
                replace_once(path, "missing", "replacement")


if __name__ == "__main__":
    unittest.main()

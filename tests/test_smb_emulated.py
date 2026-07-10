import unittest

try:
    from tools.contario.smb_emulated import classify_metatile
except ModuleNotFoundError:
    classify_metatile = None


@unittest.skipIf(classify_metatile is None, "optional map-decoder dependencies not installed")
class MetatileClassificationTests(unittest.TestCase):
    def test_known_non_solid_metatiles(self):
        self.assertEqual(classify_metatile(0x00), ("background", "passable"))
        self.assertEqual(classify_metatile(0xC2), ("coin", "passable"))
        self.assertEqual(classify_metatile(0x5F), ("hidden_block", "passable"))
        self.assertEqual(classify_metatile(0x54), ("ground", "floor"))

    def test_solid_thresholds_match_smb_tables(self):
        for value in (0x10, 0x61, 0x88, 0xC4, 0xD0):
            self.assertEqual(classify_metatile(value)[1], "solid")
        for value in (0x0F, 0x60, 0x87, 0xC0):
            self.assertEqual(classify_metatile(value)[1], "passable")

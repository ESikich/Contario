import unittest

try:
    from tools.contario.terrain import build_contra_terrain
except ModuleNotFoundError:
    build_contra_terrain = None


@unittest.skipIf(build_contra_terrain is None, "optional map-decoder dependencies not installed")
class TerrainTests(unittest.TestCase):
    def test_screen_shape_and_quadrant_deduplication(self):
        columns = [[0] * 13 for _ in range(17)]
        columns[0][0] = 0x10
        terrain = build_contra_terrain(columns)
        self.assertEqual(len(terrain.screens), 2)
        self.assertTrue(all(len(screen) == 56 for screen in terrain.screens))
        self.assertLessEqual(len(terrain.supertiles), 16)

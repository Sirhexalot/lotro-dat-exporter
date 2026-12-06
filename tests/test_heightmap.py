"""Landblock height maps, as the client stores them."""
import unittest
from pathlib import Path

from llb.dat.archive import DatArchive
from llb.dat.heightmap import height_map_id, read_height_map

CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')


class HeightMapTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = CLIENT / 'client_cell_2.dat'
        if not path.is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        cls.archive = DatArchive(path).open()

    @classmethod
    def tearDownClass(cls):
        cls.archive.close()

    def load(self, block_x, block_y):
        ident = height_map_id(2, block_x, block_y)
        data = self.archive.read(ident)
        self.assertIsNotNone(data, 'no height map for %d/%d' % (block_x, block_y))
        return read_height_map(data, ident)

    def test_map_has_33_by_33_samples(self):
        heights = self.load(239, 24)
        self.assertEqual(len(heights.values), 33 * 33)

    def test_center_height_is_a_sample(self):
        heights = self.load(239, 24)
        self.assertEqual(heights.center_height,
                         heights.values[16 * 33 + 16] / 32768.0)

    def test_height_averages_four_samples(self):
        heights = self.load(239, 24)
        expected = (heights.height_at(3, 4) + heights.height_at(4, 4)
                    + heights.height_at(3, 5) + heights.height_at(4, 5)) / 4.0
        self.assertAlmostEqual(heights.height(17.5, 22.5), expected, places=6)

    def test_wrong_record_id_is_rejected(self):
        data = self.archive.read(height_map_id(2, 239, 24))
        with self.assertRaises(ValueError):
            read_height_map(data, height_map_id(2, 239, 25))


if __name__ == '__main__':
    unittest.main()

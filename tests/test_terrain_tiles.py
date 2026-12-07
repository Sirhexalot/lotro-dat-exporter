"""Terrain radar tiles from the client, pixel-identical to the Java export."""
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / 'exporters'))
import export_terrain  # noqa: E402

CLIENT = Path.home() / 'Applications/Games/Der Herr der Ringe Online'
JAVA_RAW = Path.home() / '.cache/llb-terrain/413a712f64bb/raw'


class TerrainTileTest(unittest.TestCase):
    def setUp(self):
        if not (CLIENT / 'client_cell_1.dat').is_file():
            self.skipTest('client not installed')
        self.reference = JAVA_RAW / 'r1' / '97_43.png'
        if not self.reference.is_file():
            self.skipTest('Java reference tile not present')

    def test_a_known_tile_is_pixel_identical(self):
        with tempfile.TemporaryDirectory() as folder:
            requests = Path(folder) / 'requests.tsv'
            requests.write_text('1\t43\t97\n', encoding='utf-8')
            counters = export_terrain.export(CLIENT, requests, Path(folder) / 'raw')
            tile = Path(folder) / 'raw' / 'r1' / '97_43.png'
            self.assertEqual(counters['written'], 1)
            self.assertTrue(tile.is_file())
            mine = Image.open(tile).convert('RGB')
            reference = Image.open(self.reference).convert('RGB')
        self.assertEqual(mine.size, reference.size)
        self.assertEqual(mine.tobytes(), reference.tobytes())

    def test_an_absent_block_is_written_as_unavailable(self):
        with tempfile.TemporaryDirectory() as folder:
            requests = Path(folder) / 'requests.tsv'
            requests.write_text('1\t3\t39\n', encoding='utf-8')
            counters = export_terrain.export(CLIENT, requests, Path(folder) / 'raw')
            line = (Path(folder) / 'raw' / 'tiles.jsonl').read_text(encoding='utf-8').strip()
        self.assertEqual(counters['missing'], 1)
        self.assertIn('"available":false', line)
        self.assertIn('"key":"1/3/39"', line)


if __name__ == '__main__':
    unittest.main()

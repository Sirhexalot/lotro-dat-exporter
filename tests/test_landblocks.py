"""Landblock areas: the block map table against Companion's landblocks.xml."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
LORE = Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion/app/data/lore'
LANDLORDS = Path.home() / 'Developer/Lotro/companion/lotro-data/lore/landblocks.xml'


class LandblockTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_map_1.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not LANDLORDS.is_file():
            raise unittest.SkipTest('landblocks.xml not present')
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'landblock-areas.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_landblocks.py'),
                            '--client', str(CLIENT), '--output', str(target)],
                           check=True, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
            cls.data = json.loads(target.read_text(encoding='utf-8'))
        text = LANDLORDS.read_text(encoding='utf-8')
        cls.xml = {(m.group(1), int(m.group(2)), int(m.group(3))): int(m.group(4))
                   for m in re.finditer(
                       r'<landblock region="(\d+)" blockX="(\d+)" blockY="(\d+)" areaId="(\d+)"',
                       text)}

    def test_regions_and_blocks(self):
        self.assertEqual(sorted(self.data['regions']),
                         ['1', '14', '2', '3', '4', '5', '6'])
        self.assertGreater(sum(len(value) for value in self.data['regions'].values()),
                           450000)

    def test_areas_match_the_lore_table(self):
        same = different = 0
        for (region, block_x, block_y), area in self.xml.items():
            ours = self.data['regions'].get(region, {}).get('%d,%d' % (block_x, block_y))
            if ours is None:
                continue
            if ours == area:
                same += 1
            else:
                different += 1
        self.assertEqual(same, 51020)
        self.assertEqual(different, 0)
        # The block map index is a 16-bit value; a one-byte read used to shift
        # every pair and lost the areas at high indices (block 1/1/204 named
        # "Hobbiton-Bywater" instead of "Ephel Angren" that way).
        self.assertEqual(self.data['regions']['1']['1,204'], 1879487486)


if __name__ == '__main__':
    unittest.main()

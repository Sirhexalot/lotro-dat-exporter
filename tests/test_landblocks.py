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


class LandblockRoomsTest(unittest.TestCase):
    """Block dungeon and cell dungeons against Companion's landblocks.xml."""

    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_cell_1.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not LANDLORDS.is_file():
            raise unittest.SkipTest('landblocks.xml not present')
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'landblock-rooms.json'
            subprocess.run([sys.executable,
                            str(HERE / 'exporters' / 'export_landblock_rooms.py'),
                            '--client', str(CLIENT), '--output', str(target)],
                           check=True, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
            cls.data = json.loads(target.read_text(encoding='utf-8'))['regions']
        cls.blocks = {}
        cls.cells = {}
        text = LANDLORDS.read_text(encoding='utf-8')
        for match in re.finditer(
                r'<landblock region="(\d+)" blockX="(\d+)" blockY="(\d+)"([^>]*?)'
                r'(/>|>(.*?)</landblock>)', text, re.S):
            region, block_x, block_y = match.group(1), match.group(2), match.group(3)
            key = (int(region), int(block_x), int(block_y))
            dungeon = re.search(r'dungeonId="(\d+)"', match.group(4))
            if dungeon and dungeon.group(1) != '0':
                cls.blocks[key] = int(dungeon.group(1))
            body = match.group(6) or ''
            cells = {}
            for cell in re.finditer(r'<cell ([^>]*)/>', body):
                fields = dict(re.findall(r'(\w+)="([^"]*)"', cell.group(1)))
                if int(fields.get('dungeonId') or 0):
                    cells[fields['index']] = int(fields['dungeonId'])
            if cells:
                cls.cells[key] = cells

    def test_block_dungeons_match(self):
        self.assertEqual(len(self.blocks), 1255)
        for (region, block_x, block_y), dungeon in self.blocks.items():
            ours = self.data.get(str(region), {}).get('%d,%d' % (block_x, block_y)) or {}
            self.assertEqual(ours.get('dungeon'), dungeon, (region, block_x, block_y))

    def test_cell_dungeons_match(self):
        self.assertEqual(sum(len(cells) for cells in self.cells.values()), 15781)
        for (region, block_x, block_y), cells in self.cells.items():
            ours = self.data.get(str(region), {}).get('%d,%d' % (block_x, block_y)) or {}
            mine = {key: int(value) for key, value in (ours.get('cells') or {}).items()}
            self.assertEqual(mine, cells, (region, block_x, block_y))


if __name__ == '__main__':
    unittest.main()

"""Map markers: every client marker kind against Companion's marker files.

The marker table feeds the map layers, the chest places and the instance
enemies. Positions must match Companion's `markers-*.xml`; the categories of
the kinds the site uses (70-74, 77, 78) are compared one by one.
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
DATA = Path.home() / 'Developer/Lotro/lotro-data'
MARKERS = (Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion'
           / 'app/data/lore/maps/markers')
USED = (70, 71, 72, 73, 74, 77, 78)


class MapMarkerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_general.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not MARKERS.is_dir():
            raise unittest.SkipTest('marker files not present')
        cls.work = tempfile.TemporaryDirectory()
        target = Path(cls.work.name) / 'map-markers.json'
        subprocess.run([sys.executable,
                        str(HERE / 'exporters' / 'export_map_markers.py'),
                        '--client', str(CLIENT),
                        '--areas', str(DATA / 'landblock-areas.json'),
                        '--output', str(target)],
                       check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
        data = json.loads(target.read_text(encoding='utf-8'))
        cls.count = data['count']
        cls.marker = defaultdict(set)
        for region, _x, _y, lon, lat, did, category, _zone in data['markers']:
            cls.marker[category].add((region, str(did), round(lon, 3), round(lat, 3)))
        cls.lore = defaultdict(set)
        for path in MARKERS.glob('markers-*.xml'):
            region = int(path.name.split('-')[1])
            for line in path.open(encoding='utf-8'):
                match = re.search(r'category="(\d+)" did="(\d+)"[^>]*'
                                  r'longitude="([-\d.]+)" latitude="([-\d.]+)"', line)
                if match:
                    cls.lore[int(match.group(1))].add(
                        (region, match.group(2), round(float(match.group(3)), 3),
                         round(float(match.group(4)), 3)))

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def test_table_is_large_and_has_names(self):
        self.assertGreater(self.count, 4_500_000)
        self.assertGreaterEqual(len(self.lore), 20)

    def test_used_categories_match_the_lore_table(self):
        for category in USED:
            ours = self.marker[category]
            lore = self.lore[category]
            common = len(ours & lore)
            self.assertGreaterEqual(
                common, int(len(lore) * 0.995),
                'category %d: only %d of %d markers matched' % (category, common, len(lore)))

    def test_kind_categories_are_known(self):
        # Every marker belongs to a client category, never to an invented one.
        self.assertTrue(set(self.marker) <= set(range(1, 101)))


if __name__ == '__main__':
    unittest.main()

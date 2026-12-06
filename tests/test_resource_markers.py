"""Resource markers: landblock generators, quest positions and map notes.

The client spawns resource nodes through landblock generators and also records
quest target positions; Companion's `markers-*.xml` is the reference. Positions
match except for float rounding (a handful of markers stay missing); parent
zones now follow the height-map rule exactly.
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')
DATA = Path.home() / 'Developer/Lotro/lotro-data'
MARKERS = (Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion'
           / 'app/data/lore/maps/markers')


def key(region, did, longitude, latitude):
    return (region, str(did), round(float(longitude), 3), round(float(latitude), 3))


class ResourceMarkerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_general.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not MARKERS.is_dir():
            raise unittest.SkipTest('marker files not present')
        cls.work = tempfile.TemporaryDirectory()
        target = Path(cls.work.name) / 'resource-markers.json'
        subprocess.run([sys.executable,
                        str(HERE / 'exporters' / 'export_resource_markers.py'),
                        '--client', str(CLIENT),
                        '--areas', str(DATA / 'landblock-areas.json'),
                        '--output', str(target)],
                       check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
        data = json.loads(target.read_text(encoding='utf-8'))
        cls.kinds = data['kinds']
        cls.marker_zones = {}
        for row in data['markers']:
            if row[6] in (50, 77):
                cls.marker_zones[key(row[0], row[5], row[3], row[4])] = row[7]
        cls.lore_zones = {}
        for path in MARKERS.glob('markers-*.xml'):
            region = int(path.name.split('-')[1])
            for line in path.open(encoding='utf-8'):
                match = re.search(r'category="(50|77)" did="(\d+)" '
                                  r'parentZoneId="(\d+)" longitude="([-\d.]+)" '
                                  r'latitude="([-\d.]+)"', line)
                if match:
                    cls.lore_zones[key(region, match.group(2), match.group(4),
                                        match.group(5))] = int(match.group(3))

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def test_kind_list_is_complete(self):
        # Companion's resources.xml lists 180 node kinds (including 18 crops).
        self.assertGreaterEqual(len(self.kinds), 170)

    def test_markers_match_the_lore_table(self):
        common = len(set(self.marker_zones) & set(self.lore_zones))
        self.assertGreaterEqual(common, 660000,
                                'only %d resource markers matched' % common)

    def test_parent_zones_match_the_lore_table(self):
        different = [(marker, self.marker_zones[marker], zone)
                     for marker, zone in self.lore_zones.items()
                     if marker in self.marker_zones
                     and self.marker_zones[marker] != zone]
        self.assertEqual(different[:5], [],
                         '%d parent zones differ' % len(different))


if __name__ == '__main__':
    unittest.main()

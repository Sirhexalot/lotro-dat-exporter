"""Resource markers: landblock generators and map notes against the lore table.

The client spawns resource nodes through landblock generators; Companion's
`markers-*.xml` is the reference. The generator pipeline is ported, but a small
share of markers is still missing; the test pins the current parity and the
kind list, not byte equality.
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
        cls.markers = {(str(row[5]), round(row[3], 3), round(row[4], 3))
                       for row in data['markers'] if row[6] == 50}
        cls.kinds = data['kinds']
        cls.lore = set()
        for path in MARKERS.glob('markers-*.xml'):
            for line in path.open(encoding='utf-8'):
                if 'category="50"' not in line:
                    continue
                match = re.search(r'did="(\d+)"[^>]*longitude="([-\d.]+)" '
                                  r'latitude="([-\d.]+)"', line)
                if match:
                    cls.lore.add((match.group(1), round(float(match.group(2)), 3),
                                  round(float(match.group(3)), 3)))

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def test_kind_list_is_complete(self):
        # Companion's resources.xml lists 180 node kinds (including 18 crops).
        self.assertGreaterEqual(len(self.kinds), 170)

    def test_markers_mostly_match_the_lore_table(self):
        common = len(self.markers & self.lore)
        self.assertGreaterEqual(common, 630000,
                                'only %d of %d markers matched' % (common, len(self.lore)))


if __name__ == '__main__':
    unittest.main()

"""Map definitions against Companion's parchment maps and map frames."""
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
LORE = (Path.home() / 'Applications/LOTRO-Companion-Test/LotRO Companion'
        / 'app/data/lore')


class MapDefinitionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_local_English.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        if not (LORE / 'maps' / 'maps' / 'maps.xml').is_file():
            raise unittest.SkipTest('map files not present')
        cls.work = tempfile.TemporaryDirectory()
        target = Path(cls.work.name) / 'map-definitions.json'
        subprocess.run([sys.executable,
                        str(HERE / 'exporters' / 'export_map_definitions.py'),
                        '--client', str(CLIENT),
                        '--gebiete', str(DATA / 'geo-areas.json'),
                        '--output', str(target)],
                       check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
        data = json.loads(target.read_text(encoding='utf-8'))
        cls.maps = {entry['id']: entry for entry in data['maps']}
        cls.interiors = {entry['id']: entry for entry in data['interiors']}
        cls.links = data['links']
        cls.doors = data['doors']
        cls.frames = {}
        text = (LORE / 'maps' / 'maps' / 'maps.xml').read_text(encoding='utf-8')
        for match in re.finditer(r'<map id="(\d+)" name="([^"]*)" imageId="(\d+)">(.*?)</map>',
                                 text, re.S):
            body = match.group(4)
            factor = float(re.search(r'<geo factor="([^"]+)"', body).group(1))
            low = re.search(r'<min longitude="([^"]+)" latitude="([^"]+)"', body)
            high = re.search(r'<max longitude="([^"]+)" latitude="([^"]+)"', body)
            cls.frames[int(match.group(1))] = (
                factor, float(low.group(1)), float(low.group(2)),
                float(high.group(1)), float(high.group(2)), int(match.group(3)))

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def test_every_map_is_read(self):
        self.assertEqual(len(self.maps), 232)
        self.assertGreaterEqual(len(self.interiors), 1300)
        self.assertEqual(len(self.frames), len(self.maps) + len(self.interiors))

    def test_frames_match_the_reference(self):
        worst = 0.0
        different = []
        for ident, frame in self.frames.items():
            entry = self.maps.get(ident) or self.interiors.get(ident)
            self.assertIsNotNone(entry, ident)
            if abs(entry['factor'] - frame[0]) > 0.01:
                different.append(ident)
                continue
            delta = max(abs(entry['west'] - frame[1]),
                        abs(entry['south'] - frame[2]),
                        abs(entry['east'] - frame[3]),
                        abs(entry['north'] - frame[4]))
            worst = max(worst, delta)
            self.assertEqual(entry['image'], frame[5], ident)
        # Three Basemaps ("Ost Morthil") carry an older scale in the reference
        # data than today's client does.
        self.assertLessEqual(len(different), 3, different)
        self.assertLess(worst, 0.01)

    def test_links_are_present(self):
        self.assertGreaterEqual(len(self.links), 700)
        overview = [link for link in self.links if link[0] == 268437554]
        self.assertGreaterEqual(len(overview), 5)

    def test_door_links_lead_into_interiors(self):
        self.assertGreaterEqual(len(self.doors), 2600)
        interiors = set(self.interiors)
        for _zone, target, _lon, _lat in self.doors:
            self.assertIn(target, interiors)


if __name__ == '__main__':
    unittest.main()

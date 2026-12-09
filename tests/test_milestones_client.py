"""Milestones and camp sites read from the client, joined to real positions."""
import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from llb.catalogue import milestones

HERE = Path(__file__).resolve().parents[1]
DATA = Path.home() / 'Developer/Lotro/lotro-data'
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')


def newest(pattern, name):
    found = sorted(path for path in DATA.glob(pattern) if (path / name).is_file())
    return found[-1] if found else None


class ClientMilestonesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        export = newest('full-dat-*', 'inventory.tsv')
        positions = newest('did-positions-*', 'positions.jsonl')
        landblocks = DATA / 'landblock-areas.json'
        if export is None or positions is None or not landblocks.is_file():
            raise unittest.SkipTest('DAT export, positions or landblocks not present')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            raw = work / 'milestones-raw.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_milestones.py'),
                            '--client', str(CLIENT),
                            '--inventory', str(export / 'inventory.tsv'),
                            '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            cls.raw = json.loads(raw.read_text(encoding='utf-8'))
            cls.payload = milestones.build(raw, positions / 'positions.jsonl',
                                           landblocks, work / 'milestones.json')
        cls.entries = cls.payload['milestones']
        cls.by_id = {entry['id']: entry for entry in cls.entries}

    def test_the_client_holds_both_kinds(self):
        self.assertEqual(self.payload['count'], len(self.raw['milestones']))
        counts = Counter(entry['kind'] for entry in self.entries)
        self.assertEqual(counts, {'milestone': 14, 'camp_site': 4})

    def test_every_entry_has_three_names(self):
        for entry in self.entries:
            for language in ('de', 'en', 'fr'):
                self.assertTrue(entry['name'].get(language), (entry['id'], language))
        self.assertEqual(self.by_id[0x70003B4B]['name']['de'], 'Markstein')
        self.assertEqual(self.by_id[0x7000A2CE]['name']['de'], 'Lagerfeuerstätte')

    def test_every_source_position_is_kept(self):
        marker_ids = {'%08X' % entry['id'] for entry in self.entries}
        expected = Counter()
        with (newest('did-positions-*', 'positions.jsonl') / 'positions.jsonl').open(
                encoding='utf-8') as stream:
            for line in stream:
                row = json.loads(line)
                if row['did'] in marker_ids:
                    expected[json.dumps(row, sort_keys=True)] += 1
        actual = Counter()
        for entry in self.entries:
            for point in entry['positions']:
                row = {key: value for key, value in point.items() if key != 'area_id'}
                row['did'] = '%08X' % entry['id']
                actual[json.dumps(row, sort_keys=True)] += 1
        self.assertEqual(actual, expected)

    def test_layered_positions_stay_separate(self):
        counts = self.payload['position_counts']
        self.assertEqual(counts['milestone'], 351)
        self.assertEqual(counts['camp_site'], 129)
        self.assertEqual(counts['layered'], 92)
        layered = [point for entry in self.entries for point in entry['positions']
                   if point['layer']]
        self.assertEqual(len(layered), 92)

    def test_positions_get_the_area_of_their_block(self):
        points = [point for entry in self.entries for point in entry['positions']]
        self.assertTrue(points)
        self.assertTrue(all(point.get('area_id') for point in points))


if __name__ == '__main__':
    unittest.main()

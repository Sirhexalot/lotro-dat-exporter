"""Hobbies: which item turns up where, from the client's own find profiles.

The raw export comes from `exporters/export_hobbies.py`; the build joins it with
the item catalogue and the catalogue's area names. The checks guard the shape a
page needs: two hobbies, one entry per item, real areas, sane proficiency
windows, and no invented link.
"""
import json
import unittest
from pathlib import Path

from llb.catalogue import hobbies

HERE = Path(__file__).resolve().parents[1]
DATA = Path.home() / 'Developer/Lotro/lotro-data'
CACHE = Path.home() / '.cache/llb-catalogue'
RAW = DATA / 'hobbies-raw.json'
ITEMS = CACHE / 'items.json'
CATALOGUE = CACHE / 'catalogue.json'


def newest(pattern, name):
    found = sorted(path for path in DATA.glob(pattern) if (path / name).is_file())
    return found[-1] if found else None


class HobbyBuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not RAW.is_file():
            raise unittest.SkipTest('hobbies-raw.json not exported')
        if not ITEMS.is_file() or not CATALOGUE.is_file():
            raise unittest.SkipTest('catalogue build not present')
        cls.payload = hobbies.build(RAW, ITEMS, CATALOGUE)
        cls.items = json.loads(ITEMS.read_text(encoding='utf-8'))['items']
        cls.expected = json.loads(RAW.read_text(encoding='utf-8'))

    def test_both_hobbies_are_there(self):
        keys = sorted(entry['key'] for entry in self.payload['hobbies'].values())
        self.assertEqual(keys, ['birding', 'fishing'])
        for entry in self.payload['hobbies'].values():
            self.assertTrue(entry['name'].get('de'))
            self.assertEqual(len(entry.get('titles') or []), 5)
            for title in entry['titles']:
                self.assertTrue(title['name'].get('en'), title)
                self.assertTrue(title['name'].get('de'), title)
            self.assertGreater(entry['region_count'], 0)

    def test_every_item_carries_at_least_one_region(self):
        self.assertEqual(self.payload['counts']['items'],
                         self.expected['counts']['items'] - 4)
        for ident, entry in self.payload['item_sources'].items():
            self.assertTrue(entry['regions'], '%s ohne Fundgebiet' % ident)
            self.assertTrue(entry.get('name'), '%s ohne Namen im Katalog' % ident)
            self.assertIn(ident, self.items)

    def test_a_bird_sits_in_both_known_areas(self):
        # The client's own profile for the bird item 7006E351 (Acre-gander)
        # names the Croftlands and the Entwash; both are catalogue areas.
        entry = self.payload['item_sources']['7006E351']
        english = sorted((row['names'] or {}).get('en') for row in entry['regions'])
        self.assertEqual(english, ['Croftlands', 'Entwash'])
        for row in entry['regions']:
            self.assertEqual(sorted(row['catalogue_area']), ['de', 'en', 'fr'])

    def test_windows_and_weights_are_sane(self):
        for entry in self.payload['item_sources'].values():
            for row in entry['regions']:
                self.assertLessEqual(row['min'], row['max'], row['names'])
                self.assertGreaterEqual(row['weight'], 1, row['names'])

    def test_area_names_match_the_catalogue_tree(self):
        catalogue = json.loads(CATALOGUE.read_text(encoding='utf-8'))
        names = {value['en'] for value in (catalogue.get('area_names') or {}).values()}
        missing = set()
        for entry in self.payload['item_sources'].values():
            for row in entry['regions']:
                english = (row['names'] or {}).get('en')
                if english and english not in names:
                    missing.add(english)
        self.assertEqual(missing, set())


if __name__ == '__main__':
    unittest.main()

"""Allegiances: seven records, their deeds, travel skills and group labels.

The raw export comes from `exporters/export_allegiances.py`; the build resolves
deeds and travel skills from the same catalogue.
"""
import json
import unittest
from pathlib import Path

from llb.catalogue import allegiances

DATA = Path.home() / 'Developer/Lotro/lotro-data'
CACHE = Path.home() / '.cache/llb-catalogue'
RAW = DATA / 'allegiances-raw.json'
CATALOGUE = CACHE / 'catalogue.json'
SKILLS = CACHE / 'skills.json'
ENUMS = DATA / 'enums/enum-names.json'


class AllegianceBuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not RAW.is_file():
            raise unittest.SkipTest('allegiances-raw.json not exported')
        if not CATALOGUE.is_file() or not SKILLS.is_file():
            raise unittest.SkipTest('catalogue build not present')
        cls.payload = allegiances.build(RAW, CATALOGUE, SKILLS, ENUMS)

    def test_seven_allegiances(self):
        self.assertEqual(self.payload['count'], 7)
        self.assertEqual(self.payload['counts']['missing_deeds'], 0)
        self.assertEqual(self.payload['counts']['missing_skills'], 0)

    def test_every_allegiance_names_group_level_deeds_and_skill(self):
        for ident, entry in self.payload['allegiances'].items():
            self.assertTrue(entry['name'].get('de'), ident)
            self.assertIn(entry['group']['code'], (1, 2, 3), ident)
            self.assertTrue(entry['group']['name'].get('en'), ident)
            self.assertIn(entry['min_level'], (20, 110, 140), ident)
            self.assertEqual(len(entry['deeds']), 30, ident)
            self.assertTrue(entry['travel_skill']['name'].get('de'), ident)

    def test_the_three_groups_are_the_clients_labels(self):
        labels = {entry['group']['name']['en'] for entry in self.payload['allegiances'].values()}
        self.assertEqual(labels, {'Mordor', 'Gundabad', 'Umbar'})

    def test_deed_names_come_from_the_catalogue(self):
        catalogue = json.loads(CATALOGUE.read_text(encoding='utf-8'))
        known = {row['id']: row['name'] for row in catalogue['deeds']['en']}
        for entry in self.payload['allegiances'].values():
            for deed in entry['deeds']:
                self.assertEqual(deed['name'], known['%08X' % deed['id']])


if __name__ == '__main__':
    unittest.main()

"""Dungeons: the client's 1,325 interior records as a flat list."""
import json
import unittest
from pathlib import Path

from llb.catalogue import dungeons

DATA = Path.home() / 'Developer/Lotro/lotro-data'
RAW = DATA / 'dungeons-raw.json'
TRAITS = DATA / 'traits.json'


class DungeonTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not RAW.is_file():
            raise unittest.SkipTest('dungeons-raw.json not exported')
        cls.payload = dungeons.build(RAW, TRAITS)

    def test_every_client_dungeon_is_named(self):
        self.assertEqual(self.payload['count'], 1325)
        for ident, entry in self.payload['dungeons'].items():
            self.assertTrue(entry['name'].get('en'), ident)
            self.assertTrue(entry['name'].get('de'), ident)

    def test_a_known_house_dungeon(self):
        entry = self.payload['dungeons']['70061410']
        self.assertEqual(entry['name']['en'], '8 Honeymead Lane')
        self.assertEqual(entry['min_level'], 10)
        self.assertTrue(entry.get('summoning'))

    def test_levels_and_map_data_are_complete(self):
        counts = self.payload['counts']
        self.assertEqual(counts['with_level'], 1325)
        self.assertEqual(counts['with_map_data'], 1325)
        self.assertEqual(counts['with_requires'], 117)
        self.assertGreater(counts['with_parent'], 0)

    def test_required_trait_is_resolved(self):
        entry = self.payload['dungeons']['7001297F']
        self.assertEqual(entry['requires']['id'], 1879141627)
        self.assertEqual(entry['requires']['name']['en'], 'Seeker of Deep Places')
        self.assertEqual(entry['requires']['name']['de'], 'Erkunder der Tiefen')


if __name__ == '__main__':
    unittest.main()

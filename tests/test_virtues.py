"""Virtues keep their names and gain the client trait's description and ranks."""
import json
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import traits, virtues

DATA = Path.home() / 'Developer/Lotro/lotro-data'
REWARDS = DATA / 'rewards-2026-12-09/rewards.json'


class VirtuesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (DATA / 'traits-raw.json').is_file() or not REWARDS.is_file():
            raise unittest.SkipTest('traits raw or rewards export not present')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            traits.build(DATA / 'traits-raw.json', DATA / 'enums/enum-names.json',
                         work / 'traits.json', work / 'trees.json')
            cls.payload = virtues.build(REWARDS, work, work / 'traits.json')
        cls.by_name = {entry['name']['en']: entry for entry in cls.payload['virtues']}

    def test_twenty_virtues_with_trait_details(self):
        self.assertEqual(self.payload['count'], 20)
        self.assertTrue(all(entry.get('trait_id') for entry in self.payload['virtues']))
        innocence = self.by_name['Innocence']
        self.assertEqual(innocence['trait_id'], 1879072888)
        self.assertEqual(innocence['max_rank'], 108)
        self.assertEqual(innocence['min_level'], 1)
        self.assertEqual(innocence['description']['en'],
                         'Your innocence can be used as a shield.')
        self.assertTrue(innocence['icon'])


if __name__ == '__main__':
    unittest.main()

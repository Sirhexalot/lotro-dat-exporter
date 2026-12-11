"""Cosmetic pets: skill, companion record and model in one entry.

The raw export comes from `exporters/export_cosmetic_pets.py`. The checks pin
the chain (skill -> effect -> companion -> model) and refuse an invented label:
a classification code without an enum name keeps its number.
"""
import json
import unittest
from pathlib import Path

from llb.catalogue import cosmetic_pets

DATA = Path.home() / 'Developer/Lotro/lotro-data'
CACHE = Path.home() / '.cache/llb-catalogue'
RAW = DATA / 'cosmetic-pets-raw.json'
COLLECTIONS = CACHE / 'collections.json'
ENUMS = DATA / 'enums/enum-names.json'


class CosmeticPetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not RAW.is_file():
            raise unittest.SkipTest('cosmetic-pets-raw.json not exported')
        if not COLLECTIONS.is_file():
            raise unittest.SkipTest('catalogue build not present')
        cls.payload = cosmetic_pets.build(RAW, COLLECTIONS, ENUMS)

    def test_every_pet_has_name_companion_and_model(self):
        self.assertEqual(self.payload['count'], 626)
        for ident, entry in self.payload['pets'].items():
            self.assertTrue(entry['name'].get('de'), ident)
            self.assertIn('initial_name', entry, ident)
            self.assertIn('creature', entry, ident)
            self.assertTrue(entry['creature']['species']['name'], ident)

    def test_a_known_pet_carries_its_chain(self):
        entry = self.payload['pets']['7006FDBA']
        self.assertEqual(entry['name']['en'], 'Able Ice-shore Fisher')
        self.assertEqual(entry['initial_name']['en'], 'Angler')
        self.assertEqual(entry['quality'], 5)
        self.assertIn('Limited time', entry['source_text']['en'])
        self.assertEqual(entry['creature']['alignment']['name']['en'], 'Neutral')

    def test_flags_and_collections_come_from_the_client(self):
        counts = self.payload['counts']
        self.assertEqual(counts['hidden'], 99)
        self.assertEqual(counts['store'], 55)
        self.assertGreater(counts['in_collections'], 0)
        for entry in self.payload['pets'].values():
            for collection in entry.get('collections') or []:
                self.assertEqual(collection['tab'], 'pets')

    def test_unknown_classification_keeps_its_number(self):
        entry = self.payload['pets']['7006FDBA']
        genus = entry['creature']['genus']
        if genus['name'] is None:
            self.assertIsInstance(genus['code'], int)
            self.assertGreater(genus['code'], 0)


if __name__ == '__main__':
    unittest.main()

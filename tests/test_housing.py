"""Housing: 227 houses in 13 homesteads, with type and flags from the client."""
import json
import unittest
from pathlib import Path

from llb.catalogue import housing

DATA = Path.home() / 'Developer/Lotro/lotro-data'
RAW = DATA / 'housing-raw.json'
ENUMS = DATA / 'enums/enum-names.json'
TRAITS = DATA / 'traits.json'


class HousingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not RAW.is_file():
            raise unittest.SkipTest('housing-raw.json not exported')
        cls.payload = housing.build(RAW, ENUMS, TRAITS)

    def test_counts(self):
        counts = self.payload['counts']
        self.assertEqual(counts['houses'], 227)
        self.assertEqual(counts['homesteads'], 13)
        self.assertEqual(counts['premium'], 88)
        self.assertEqual(counts['kinship'], 25)
        self.assertEqual(counts['placeholder_descriptions'], 3)

    def test_a_known_house(self):
        entry = self.payload['houses']['7000B018']
        self.assertEqual(entry['address']['en'], '2 Rubin Road')
        self.assertEqual(entry['homestead']['name']['en'], 'Bree-land Homesteads')
        self.assertEqual(entry['type']['name']['en'], 'Standard House')
        self.assertEqual(entry['value_tier'], 3)

    def test_no_placeholder_text_is_published(self):
        for entry in self.payload['houses'].values():
            for text in (entry.get('description') or {}).values():
                self.assertNotIn('FIXME', text or '')
            self.assertTrue(entry['homestead']['name'].get('en'))

    def test_every_house_names_its_type(self):
        self.assertEqual(self.payload['counts']['with_type_name'], 227)

    def test_characteristic_ids_resolve_to_trait_names(self):
        self.assertEqual(self.payload['counts']['with_characteristic_traits'], 225)
        entry = self.payload['houses']['7000B528']
        names = [row['name']['en'] for row in entry['characteristic_traits']]
        self.assertEqual(names, ['Bree-land Home', 'Travel to Personal House'])


if __name__ == '__main__':
    unittest.main()

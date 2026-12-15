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

    def test_homesteads_carry_plot_and_instance_template_fields(self):
        self.assertEqual(self.payload['counts']['with_house_plots'], 13)
        bree = self.payload['homesteads']['7000B016']
        self.assertEqual(bree['houses'], 32)       # two extra house records
        self.assertEqual(bree['house_plots'], 30)  # HouseList_HouseArray
        self.assertEqual(bree['initial_instances'], 10)
        self.assertEqual(bree['rollout_step'], 3)
        self.assertEqual(bree['occupancy_threshold'], 0.8)
        rivendell = self.payload['homesteads']['7006E936']
        self.assertEqual(rivendell['house_plots'], 7)
        self.assertEqual(rivendell['houses'], 7)
        self.assertEqual(rivendell['initial_instances'], 15)
        self.assertEqual(rivendell['rollout_step'], 5)
        self.assertEqual(rivendell['occupancy_threshold'], 0.7)
        rohan = self.payload['homesteads']['7002EB24']
        self.assertEqual(rohan['initial_instances'], 1)
        self.assertEqual(rohan['rollout_step'], 1)
        # The total number of live neighbourhoods is not a static template field.
        for homestead in self.payload['homesteads'].values():
            self.assertNotIn('neighbourhoods', homestead)


if __name__ == '__main__':
    unittest.main()

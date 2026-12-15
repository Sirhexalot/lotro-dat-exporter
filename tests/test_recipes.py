"""The neutral recipe file must lose nothing from the recipe export."""
import json
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import recipes

DATA = Path.home() / 'Developer/Lotro/lotro-data'
SOURCE = DATA / 'rezepte-2026-12-09/recipes.json'
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')


class RecipeCatalogueTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not SOURCE.is_file():
            raise unittest.SkipTest('recipe export not present')
        cls.raw = json.loads(SOURCE.read_text(encoding='utf-8'))

    def test_count_and_a_known_recipe(self):
        with tempfile.TemporaryDirectory() as folder:
            catalogue = recipes.build(SOURCE, folder)
            written = json.loads((Path(folder) / 'recipes.json').read_text(encoding='utf-8'))
        self.assertEqual(catalogue['count'], 7930)
        self.assertEqual(written['count'], 7930)
        recipe = written['recipes'][0]
        self.assertEqual(recipe['id'], '70001A60')
        self.assertEqual(recipe['result'], ['70001A64', 1])
        self.assertEqual(recipe['profession'], '70001A62')
        self.assertEqual(recipe['tier'], 4)
        self.assertEqual(recipe['ingredients'][0], {'item_id': '70001A65', 'quantity': 1})
        self.assertEqual(written['items']['700005B4']['quality'], 4)
        # A multi-output recipe keeps every result pair.
        heraldry = next(r for r in written['recipes'] if r['id'] == '70061C73')
        self.assertEqual(len(heraldry['outputs']), 4)

    def test_extra_client_fields_round_trip(self):
        record = {'id': 'X', 'r': ['A', 1], 'i': [['B', 2]], 'xp': 4,
                  'cd': 64800, 'gld': True, 'ot': False,
                  'fac': {'de': 'Überragende Werkbank', 'en': 'Superior Workbench'}}
        readable = recipes.recipe_to_catalogue(record)
        self.assertEqual(readable['xp'], 4)
        self.assertEqual(readable['cooldown'], 64800)
        self.assertIs(readable['guild'], True)
        self.assertIs(readable['one_time'], False)
        self.assertEqual(readable['facility']['en'], 'Superior Workbench')
        self.assertEqual(recipes.recipe_to_source(readable), record)

    def test_cooldown_and_missing_facilities_come_from_the_client(self):
        with tempfile.TemporaryDirectory() as folder:
            catalogue = recipes.build(SOURCE, folder)
        rows = {row['id']: row for row in catalogue['recipes']}
        self.assertEqual(sum(1 for row in rows.values() if 'cooldown' in row), 2262)
        self.assertEqual(rows['70012EE1']['cooldown'], 64800)
        self.assertEqual(rows['70012EE5']['cooldown'], 237600)
        self.assertEqual(rows['70012EED']['cooldown'], 583200)
        self.assertNotIn('cooldown', rows['70001A60'])
        # 357 recipes state no facility effect property at all; the export
        # keeps them without a facility instead of inventing one.
        self.assertEqual(sum(1 for row in rows.values() if 'facility' not in row), 357)
        self.assertEqual(rows['70012EE1']['facility']['en'], 'Superior Forge')

    def test_cooldown_control_resolves_the_duration_types(self):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            self.skipTest('LOTRO client not installed')
        from llb.dat.backend import read_records, weenie_content_id
        ident = weenie_content_id(CLIENT, 'CooldownControl')
        rows, errors = read_records(CLIENT, ['en'], ['%08X' % ident])
        self.assertEqual(errors, [])
        entries = ((rows.get('%08X' % ident) or {}).get('properties') or {})
        values = {entry['CooldownControl_DurationType']:
                  entry['CooldownControl_DurationValue']
                  for entry in entries.get('CooldownControl_DurationMapList') or []}
        self.assertEqual(values[35], 64800.0)
        self.assertEqual(values[36], 237600.0)
        self.assertEqual(values[38], 583200.0)

    def test_every_field_round_trips(self):
        for recipe in self.raw['recipes']:
            self.assertEqual(recipes.recipe_to_source(recipes.recipe_to_catalogue(recipe)),
                             recipe, 'fields lost for recipe %s' % recipe['id'])
        for ident, record in self.raw['items'].items():
            self.assertEqual(recipes.item_to_source(recipes.item_to_catalogue(record)),
                             record, 'fields lost for item %s' % ident)

    def test_edges_are_evidenced(self):
        with tempfile.TemporaryDirectory() as folder:
            recipes.build(SOURCE, folder)
            edges = json.loads((Path(folder) / 'recipe-edges.json').read_text(encoding='utf-8'))
        kinds = {edge['kind'] for edge in edges['edges']}
        self.assertEqual(kinds, {'result', 'ingredient'})
        sample = next(edge for edge in edges['edges']
                      if edge['from']['id'] == '70001A60' and edge['kind'] == 'result')
        self.assertEqual(sample['to'], {'type': 'item', 'id': '70001A64'})
        self.assertEqual(sample['source'], 'r')


if __name__ == '__main__':
    unittest.main()

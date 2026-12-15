"""The neutral recipe file must lose nothing from the recipe export."""
import json
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import recipes

SOURCE = Path.home() / 'Developer/Lotro/lotro-data/rezepte-2026-12-07/recipes.json'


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
                  'gld': True, 'ot': False,
                  'fac': {'de': 'Überragende Werkbank', 'en': 'Superior Workbench'}}
        readable = recipes.recipe_to_catalogue(record)
        self.assertEqual(readable['xp'], 4)
        self.assertIs(readable['guild'], True)
        self.assertIs(readable['one_time'], False)
        self.assertEqual(readable['facility']['en'], 'Superior Workbench')
        self.assertEqual(recipes.recipe_to_source(readable), record)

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

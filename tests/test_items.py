"""The neutral item file must lose nothing from the client export."""
import json
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import items

SOURCE = Path.home() / 'Developer/Lotro/lotro-data/items-2026-11-08/items.json'


class ItemCatalogueTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not SOURCE.is_file():
            raise unittest.SkipTest('item export not present')
        cls.raw = json.loads(SOURCE.read_text(encoding='utf-8'))['items']

    def test_counts_and_a_known_item(self):
        with tempfile.TemporaryDirectory() as folder:
            catalogue = items.build(SOURCE, folder)
            written = json.loads((Path(folder) / 'items.json').read_text(encoding='utf-8'))
            variants = json.loads((Path(folder) / 'item-variants-de.json').read_text(encoding='utf-8'))
        self.assertEqual(catalogue['count'], 152088)
        self.assertEqual(written['count'], 152088)
        entry = written['items']['70000411']
        self.assertEqual(entry['name']['de'], 'Hengaim')
        self.assertEqual(entry['item_level'], 15)
        self.assertEqual(entry['min_level'], 15)
        self.assertEqual(entry['category'], 'ARMOUR')
        self.assertEqual(entry['slot'], 'HAND')
        self.assertEqual(entry['armour_type'], 'LIGHT')
        self.assertEqual(entry['icon'], 1090520031)
        self.assertEqual(variants['kind'], 'item-variants')
        self.assertEqual(variants['language'], 'de')

    def test_missing_class_labels_are_absent_codes_not_mapping_gaps(self):
        latest = Path.home() / 'Developer/Lotro/lotro-data/items-2026-12-09/items.json'
        enums_path = Path.home() / 'Developer/Lotro/lotro-data/enums/enum-names.json'
        if not latest.is_file() or not enums_path.is_file():
            self.skipTest('newest item export or enums not present')
        raw = json.loads(latest.read_text(encoding='utf-8'))['items']
        without = [ident for ident, record in raw.items() if 'iclass' not in record]
        self.assertEqual(len(without), 27)
        table = json.loads(enums_path.read_text(encoding='utf-8')).get('ItemClass') or {}
        codes = {record['iclass'] for record in raw.values() if 'iclass' in record}
        self.assertTrue(all(str(code) in table for code in codes))

    def test_extra_client_fields_round_trip(self):
        record = {'n': {'en': 'Example'}, 'ic': 1, 'val': 200,
                  'icb': 109, 'ics': 3, 'icu': 4, 'iclass': 82}
        readable = items.item_to_catalogue(record, {82: {'en': 'Home: Music'}})
        self.assertEqual(readable['value'], 200)
        self.assertEqual(readable['icon_background'], 109)
        self.assertEqual(readable['icon_shadow'], 3)
        self.assertEqual(readable['icon_underlay'], 4)
        self.assertEqual(readable['item_class'], 82)
        self.assertEqual(readable['item_class_label']['en'], 'Home: Music')
        self.assertEqual(items.item_to_source(readable), record)

    def test_every_field_round_trips(self):
        for ident, record in self.raw.items():
            self.assertEqual(items.item_to_source(items.item_to_catalogue(record)), record,
                             'fields lost for item %s' % ident)

    def test_edges_come_from_the_item_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            items.build(SOURCE, folder)
            edges = json.loads((Path(folder) / 'item-edges.json').read_text(encoding='utf-8'))
        kinds = {edge['kind'] for edge in edges['edges']}
        self.assertTrue({'requires_level', 'requires_class', 'member_of',
                         'same_as'} <= kinds)
        self.assertLessEqual(kinds, set(edges['vocabulary']))
        sample = next(edge for edge in edges['edges']
                      if edge['from']['id'] == '70000411' and edge['kind'] == 'requires_level')
        self.assertEqual(sample['to'], {'type': 'level', 'id': '15'})
        self.assertEqual(sample['source'], 'ml')

    def test_same_as_groups_use_first_available_name_and_same_slot(self):
        """Missing translations do not prevent a primary-name group."""
        groups = items.same_as_groups({
            '70000002': {'name': {'de': 'Schild', 'en': 'Shield', 'fr': 'Bouclier'},
                         'category': 'ARMOUR', 'slot': 'OFF_HAND'},
            '70000001': {'name': {'de': 'Schild', 'en': 'Shield', 'fr': 'Bouclier'},
                         'category': 'ARMOUR', 'slot': 'OFF_HAND'},
            # another slot is another object
            '70000003': {'name': {'de': 'Schild', 'en': 'Shield', 'fr': 'Bouclier'},
                         'category': 'ARMOUR', 'slot': 'HAND'},
            # English is the first available name when German is absent.
            '70000004': {'name': {'de': 'Schild', 'en': 'Shield'},
                         'category': 'ARMOUR', 'slot': 'OFF_HAND'},
            '70000005': {'name': {'en': 'Shield', 'fr': 'Bouclier'},
                         'category': 'ARMOUR', 'slot': 'OFF_HAND'},
            '70000006': {'name': {'fr': 'Bouclier'},
                         'category': 'ARMOUR', 'slot': 'OFF_HAND'},
            '70000007': {'name': {'en': 'Shield'},
                         'category': 'ARMOUR', 'slot': 'OFF_HAND'},
        })
        self.assertEqual(groups[('Schild', 'ARMOUR', 'OFF_HAND')],
                         ['70000001', '70000002', '70000004'])
        self.assertEqual(groups[('Schild', 'ARMOUR', 'HAND')], ['70000003'])
        self.assertEqual(groups[('Shield', 'ARMOUR', 'OFF_HAND')],
                         ['70000005', '70000007'])
        self.assertEqual(groups[('Bouclier', 'ARMOUR', 'OFF_HAND')], ['70000006'])

    def test_display_groups_are_per_language_and_ignore_category_and_slot(self):
        source = {
            '70000002': {'name': {'de': 'Gleicher Name', 'en': 'Same Name'}, 'category': 'ARMOUR', 'slot': 'HEAD'},
            '70000001': {'name': {'de': 'Gleicher Name', 'en': 'Same Name'}, 'category': 'ITEM', 'slot': 'HAND'},
            '70000003': {'name': {'en': 'Same Name'}, 'category': 'ARMOUR', 'slot': 'HEAD'},
        }
        groups = items.item_variant_groups(source, 'de')
        self.assertEqual(groups, {'70000001': ['70000001', '70000002']})
        self.assertEqual(items.item_variant_groups(source, 'en'),
                         {'70000001': ['70000001', '70000002', '70000003']})
        self.assertEqual(items.item_variant_groups(source, 'fr'), {})
        self.assertEqual(items.display_name('A\u00a0Name[[p]'), 'a name')

    def test_large_display_group_has_218_members(self):
        groups = items.item_variant_groups(
            {ident: items.item_to_catalogue(record) for ident, record in self.raw.items()},
            'de')
        self.assertEqual(max(map(len, groups.values())), 218)

    def test_large_same_as_group_has_218_members(self):
        groups = items.same_as_groups({
            ident: items.item_to_catalogue(record)
            for ident, record in self.raw.items()
        })
        self.assertEqual(max(map(len, groups.values())), 218)


if __name__ == '__main__':
    unittest.main()

"""The neutral item file must lose nothing from the client export."""
import json
import tempfile
import unittest
from pathlib import Path

from lotro_dat_exporter.catalogue import items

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

    def test_every_field_round_trips(self):
        for ident, record in self.raw.items():
            self.assertEqual(items.item_to_source(items.item_to_catalogue(record)), record,
                             'fields lost for item %s' % ident)


if __name__ == '__main__':
    unittest.main()

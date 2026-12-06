"""The neutral stat file must lose nothing from the client stat export."""
import json
import tempfile
import unittest
from pathlib import Path

from lotro_dat_exporter.catalogue import item_stats

SOURCE = Path.home() / 'Developer/Lotro/lotro-data/items-stats-2026-11-08/items-stats.json'


class ItemStatsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not SOURCE.is_file():
            raise unittest.SkipTest('item stat export not present')
        cls.raw = json.loads(SOURCE.read_text(encoding='utf-8'))

    def test_counts_labels_and_a_known_item(self):
        with tempfile.TemporaryDirectory() as folder:
            catalogue = item_stats.build(SOURCE, folder)
            written = json.loads((Path(folder) / 'item-stats.json').read_text(encoding='utf-8'))
        self.assertEqual(catalogue['count'], 92224)
        self.assertEqual(written['count'], 92224)
        self.assertEqual(written['labels']['de']['WILL'], 'Wille')
        entry = written['items']['70000411']
        self.assertEqual(entry['item_level'], 15)
        self.assertIn(['WILL', 3], entry['stats'])

    def test_every_field_round_trips(self):
        for ident, record in self.raw['items'].items():
            self.assertEqual(item_stats.item_to_source(item_stats.item_to_catalogue(record)),
                             record, 'fields lost for item %s' % ident)


if __name__ == '__main__':
    unittest.main()

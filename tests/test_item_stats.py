"""The neutral item stat export must reproduce the lore-based file.

The old export was generated from `items.xml`, `stats.xml` and
`progressions.xml`; the new one reads the client item records (`Mod_Array`), the
root item level and the linear curves. It keeps two limits of the old file on
purpose (only plain additions without a level range, no description override)
so the site data does not change beyond real client drift.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import item_stats

HERE = Path(__file__).resolve().parents[1]
DATA = Path.home() / 'Developer/Lotro/lotro-data'
REFERENCE = DATA / 'items-stats-2026-11-08/items-stats.json'
RAW = DATA / 'items-raw.jsonl'
META = DATA / 'items-meta.json'
PROGRESSIONS = DATA / 'progressions.json'
STATS = DATA / 'stats.json'


class ItemStatsExportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (RAW.is_file() and META.is_file() and PROGRESSIONS.is_file()
                and STATS.is_file()):
            raise unittest.SkipTest('neutral inputs not present')
        cls.work = tempfile.TemporaryDirectory()
        target = Path(cls.work.name) / 'item-stats.json'
        subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_item_stats.py'),
                        '--items-raw', str(RAW), '--items-meta', str(META),
                        '--progressions', str(PROGRESSIONS), '--stats', str(STATS),
                        '--output', str(target)],
                       check=True, stdout=subprocess.DEVNULL)
        cls.export = json.loads(target.read_text(encoding='utf-8'))

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def test_same_items_and_labels(self):
        self.assertEqual(self.export['count'], 92224)
        self.assertEqual(self.export['labels']['de']['WILL'], 'Wille')
        # ARMOUR stays untranslated in the client; the site names it itself.
        self.assertEqual(self.export['labels']['fr']['ARMOUR'], 'Armour')
        entry = self.export['items']['70000411']
        self.assertEqual(entry['item_level'], 15)
        self.assertIn(['WILL', 3], entry['stats'])
        self.assertIn(['ARMOUR', 21], entry['stats'])
        # The plain bonuses name the curve behind them.
        self.assertEqual(entry['curves'], [['WILL', 1879211576],
                                           ['ARMOUR', 1879051115]])

    def test_reproduces_the_lore_export_except_client_drift(self):
        if not REFERENCE.is_file():
            self.skipTest('old lore export not present')
        old = json.loads(REFERENCE.read_text(encoding='utf-8'))['items']
        self.assertEqual(set(self.export['items']), set(old))
        changed = [ident for ident, record in old.items()
                   if record['l'] != self.export['items'][ident]['item_level']
                   or record['s'] != self.export['items'][ident]['stats']]
        # The client re-pointed the stat curves of 17 high-level items after the
        # lore file was written; everything else is field-identical.
        self.assertLessEqual(len(changed), 20, changed)
        self.assertIn('70076EA3', changed)
        self.assertEqual(self.export['items']['70076EA3']['stats'][0], ['VITALITY', 2851])
        self.assertEqual(old['70076EA3']['s'][0], ['VITALITY', 2500])

    def test_catalogue_stage_keeps_the_curves(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'source.json'
            target.write_text(json.dumps(self.export), encoding='utf-8')
            catalogue = item_stats.build(target, folder)
            written = json.loads((Path(folder) / 'item-stats.json').read_text(encoding='utf-8'))
        self.assertEqual(written['count'], 92224)
        self.assertEqual(catalogue['items']['70000411']['curves'],
                         [['WILL', 1879211576], ['ARMOUR', 1879051115]])


if __name__ == '__main__':
    unittest.main()

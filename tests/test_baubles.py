"""Baubles: the directory read and the shape of one bauble."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from llb.catalogue import baubles as baubles_module

HERE = Path(__file__).resolve().parents[1]
CLIENT = Path('/Users/adrian/Applications/Games/Der Herr der Ringe Online')


class BaublesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (CLIENT / 'client_gamelogic.dat').is_file():
            raise unittest.SkipTest('LOTRO client not installed')
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            raw = work / 'baubles-raw.json'
            subprocess.run([sys.executable, str(HERE / 'exporters' / 'export_baubles.py'),
                            '--client', str(CLIENT), '--output', str(raw)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            baubles_module.build(raw, work / 'baubles.json')
            payload = json.loads((work / 'baubles.json').read_text(encoding='utf-8'))
        cls.payload = payload
        cls.baubles = payload['baubles']
        cls.by_id = {entry['id']: entry for entry in cls.baubles}

    def test_directory_membership(self):
        # 98 on the 08.12.2026 client; the two category-166 skills outside the
        # directory are placeholders and stay out.
        self.assertEqual(self.payload['count'], 98)
        self.assertNotIn(1879528396, self.by_id)  # 700747CC Foe-shot Fireworks
        self.assertNotIn(1879544496, self.by_id)  # 700756B0 Blue Fireworks

    def test_every_bauble_has_three_names(self):
        for entry in self.baubles:
            for language in ('de', 'en', 'fr'):
                self.assertTrue(entry['name'].get(language), (entry['id'], language))

    def test_the_known_bauble(self):
        entry = self.by_id[1879495171]  # 7006D203, from the panel's first page
        self.assertEqual(entry['name']['de'], 'Beeindruckender Kürbis')
        self.assertEqual(entry['name']['en'], 'Impressive Pumpkin')
        self.assertFalse(entry['hidden'])
        self.assertFalse(entry['store'])
        # The source repeats the description; it is left out, as the panel does.
        self.assertNotIn('source', entry)

    def test_a_bauble_with_its_own_source(self):
        # The sandstorm names its reputation vendor instead.
        entries = [entry for entry in self.baubles
                   if 'Sandsturm' in (entry['name']['de'] or '')]
        self.assertTrue(entries)
        for entry in entries:
            # The source starts with the description, then names the vendor and
            # the reputation tier; the ${PLAYERNAME} choice is resolved.
            self.assertIn('Beim Ruf-Tauschhändler verfügbar', entry['source']['de'],
                          entry['id'])
            self.assertNotIn('\\q', entry['source']['de'])
            self.assertNotIn('${', entry['source']['de'])
    def test_store_baubles(self):
        stores = [entry for entry in self.baubles if entry['store']]
        self.assertTrue(stores)
        self.assertIn('Gilded Caravan Market Stall',
                      [entry['name']['en'] for entry in stores])

    def test_counts_match_the_list(self):
        counts = self.payload['counts']
        self.assertEqual(counts['baubles'], len(self.baubles))
        self.assertEqual(counts['visible'],
                         sum(1 for entry in self.baubles if not entry['hidden']))


if __name__ == '__main__':
    unittest.main()
